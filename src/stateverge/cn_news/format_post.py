"""Assemble a drafts row into a single, compact Stateverge X post.

X weights most CJK characters as 2 towards the 280-char limit, so a Chinese
post really only has ~140 characters of budget. This favors ONE tight post
over the old verbose 4-section thread: short fact clause, short why-it-
matters, short CN read, short watch-for — all fields aggressively trimmed to
fit, no section headers eating the budget. Only falls back to a 2-tweet
thread if it truly can't be compressed further without losing the point.
"""
from __future__ import annotations

import re
import sqlite3

MAX_WEIGHT = 280


def _weight(text: str) -> int:
    """Approximates X's CJK-aware character weighting (CJK+ = 2, else 1)."""
    total = 0
    for ch in text:
        total += 2 if ord(ch) > 0x2E7F else 1
    return total


def _trim_to_weight(text: str, budget: int) -> str:
    text = text.strip()
    if _weight(text) <= budget:
        return text
    out = []
    used = 0
    for ch in text:
        w = 2 if ord(ch) > 0x2E7F else 1
        if used + w > budget - 1:  # leave room for the ellipsis
            out.append("…")
            break
        out.append(ch)
        used += w
    return "".join(out)


def _first_clause(text: str, max_chars: int) -> str:
    text = (text or "").strip()
    for sep in ("。", "；", ";", "."):
        if sep in text:
            text = text.split(sep, 1)[0] + ("" if sep == "." else sep)
            break
    return text if len(text) <= max_chars else text[: max(0, max_chars - 1)] + "…"


def _assemble(draft: sqlite3.Row, warn: str, budgets: dict[str, int]) -> str:
    what = _first_clause(draft["what_happened"], budgets["what"])
    changed = _first_clause(draft["what_actually_changed"], budgets["changed"])
    why = _first_clause(draft["why_it_matters"], budgets["why"])
    cn = _first_clause(draft["cn_context"], budgets["cn"])
    watch = _first_clause(draft["what_to_watch_next"], budgets["watch"])

    compact = f"🇺🇸{warn}{what}"
    if changed and budgets["changed"] > 0 and changed not in what:
        compact += f"（{changed}）"
    compact += f"\n为什么重要：{why}"
    compact += f"\n🇨🇳解读：{cn}"
    compact += f"\n盯：{watch}"
    return compact


# Each step shrinks every field a bit more before dropping anything outright —
# a shorter version of all four parts beats a full version of only two.
SHRINK_STEPS: tuple[dict[str, int], ...] = (
    {"what": 70, "changed": 40, "why": 45, "cn": 55, "watch": 35},
    {"what": 55, "changed": 25, "why": 32, "cn": 40, "watch": 26},
    {"what": 42, "changed": 0, "why": 22, "cn": 28, "watch": 18},
    {"what": 32, "changed": 0, "why": 16, "cn": 20, "watch": 14},
)


def build_post_text(draft: sqlite3.Row) -> dict:
    confidence = (draft["confidence"] or "").lower()
    warn = "⚠️未获官方确认 " if confidence == "low" else ""

    compact = None
    for budgets in SHRINK_STEPS:
        candidate = _assemble(draft, warn, budgets)
        if _weight(candidate) <= MAX_WEIGHT:
            compact = candidate
            break

    if compact is not None:
        return {"mode": "single", "tweets": [compact]}

    # Every shrink step still overflowed (rare — only very long source fields
    # hit this). Fall back to the tightest version, hard-trimmed, as one tweet
    # rather than a thread: a slightly clipped single post beats fragmenting
    # a supposedly "compact" format into multiple tweets.
    tightest = _assemble(draft, warn, SHRINK_STEPS[-1])
    return {"mode": "single", "tweets": [_trim_to_weight(tightest, MAX_WEIGHT)]}


RACE_TYPE_LABEL = {"senate": "参议院", "governor": "州长", "house": "众议院"}

BASIS_LABEL = {"media_narrative": "近期媒体报道", "poll_average": "民调平均"}


def build_race_post_text(snap: sqlite3.Row) -> dict:
    race_label = RACE_TYPE_LABEL.get(snap["race_type"], snap["race_type"])
    header = f"🗳️{snap['state']}·{race_label}选情"

    r_line = f"共和党：{snap['candidate_r'] or '未确认'}"
    d_line = f"民主党：{snap['candidate_d'] or '未确认'}"

    status_steps = (90, 60, 40)
    hist_steps = (60, 40, 25)
    whats_new_steps = (0, 0, 0)  # dropped first when shrinking, not truncated-in-place

    for i, (s_budget, h_budget) in enumerate(zip(status_steps, hist_steps)):
        status = _trim_to_weight(snap["near_term_status"] or "", s_budget)
        basis_note = f"（{BASIS_LABEL.get(snap['basis'], snap['basis'])}"
        basis_note += f"·截至{snap['data_as_of']}）" if snap["data_as_of"] else "）"
        hist = _trim_to_weight(snap["historical_lean"] or "", h_budget)

        lines = [header, r_line, d_line, f"近期：{status}{basis_note}", f"历史：{hist}"]
        if i == 0 and snap["whats_new"]:
            lines.append(f"新变化：{_trim_to_weight(snap['whats_new'], 40)}")
        candidate = "\n".join(lines)
        if _weight(candidate) <= MAX_WEIGHT:
            return {"mode": "single", "tweets": [candidate]}

    # last resort: hard-trim the tightest version
    lines = [header, r_line, d_line, f"近期：{_trim_to_weight(snap['near_term_status'] or '', 40)}",
             f"历史：{_trim_to_weight(snap['historical_lean'] or '', 25)}"]
    return {"mode": "single", "tweets": [_trim_to_weight("\n".join(lines), MAX_WEIGHT)]}


def _complete_sentences_within(text: str, budget: int) -> str:
    """Greedily keeps whole sentences (split on 。！？) until the next one
    would overflow budget — never cuts a sentence in half. May return ''
    if even the first sentence doesn't fit, letting the caller drop the field
    entirely rather than show a fragment."""
    text = (text or "").strip()
    if not text:
        return ""
    if _weight(text) <= budget:
        return text
    parts = re.split(r"(?<=[。！？])", text)
    out = ""
    for part in parts:
        candidate = out + part
        if _weight(candidate) > budget:
            break
        out = candidate
    return out.strip()


LONG_FORM_SOFT_CAP = 1200  # sanity cap only — @StatevergeCN has Premium (confirmed via
# GET /2/users: subscription_type=Premium), which auto-upgrades any post over 280
# chars to a full-length "note_tweet" with no truncation. No more sentence-dropping
# compression needed — write complete, natural paragraphs instead.


def build_quote_post_text(c: sqlite3.Row) -> dict:
    speaker = c["speaker"]
    title = f"（{c['speaker_title']}）" if c["speaker_title"] else ""
    quote = (c["quote_zh"] or "").strip()
    quote_en = c["quote_en"] or ""
    why_now = (c["why_now_zh"] if "why_now_zh" in c.keys() else "") or ""

    lines = [f"💬{speaker}{title}：“{quote}”", f'原文："{quote_en}"']
    if c["context_zh"]:
        lines.append(f"\n背景：{c['context_zh']}")
    if why_now:
        lines.append(f"\n为什么现在：{why_now}")
    if c["interpretation_zh"]:
        lines.append(f"\nStateverge解读：{c['interpretation_zh']}")
    lines.append("\nStateverge Archive")

    text = "\n".join(lines)
    if _weight(text) > LONG_FORM_SOFT_CAP:
        text = _trim_to_weight(text, LONG_FORM_SOFT_CAP)
    return {"mode": "single", "tweets": [text]}


def build_official_post_text(t: sqlite3.Row) -> dict:
    label = t["source_label"] if "source_label" in t.keys() else "白宫官方文件"
    for summary_budget in (140, 100, 60, 30):
        title = _trim_to_weight(t["title_zh"], 60)
        summary = _trim_to_weight(t["summary_zh"], summary_budget)
        text = f"📄{label}\n{title}\n{summary}"
        if _weight(text) <= MAX_WEIGHT:
            return {"mode": "single", "tweets": [text]}
    return {"mode": "single", "tweets": [_trim_to_weight(text, MAX_WEIGHT)]}
