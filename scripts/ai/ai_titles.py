"""OpenAI-written YouTube titles for every StateVerge channel.

Owner rule (2026-10-16): all titles come from OpenAI. There is no template
fallback; if the model cannot produce a valid title after retries this raises
TitleGenerationError and the caller must NOT publish. The model is called only
through the controlled ai_client (task whitelist, budgets, redaction, ledger).

Validation is done in code, not trusted to the prompt: required terms must be
present, the title must not already exist on the channel, length and language
must fit.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any, Iterable

try:  # works both as `ai.ai_titles` (scripts on sys.path) and standalone
    from ai.ai_client import ai_request
except ImportError:  # pragma: no cover
    from ai_client import ai_request  # type: ignore

REPO = Path(__file__).resolve().parents[2]
HISTORY_CSV = REPO / "data" / "youtube" / "upload_history.csv"

# kind -> (ai_client task, language, hard channel brief shown to the model)
KINDS: dict[str, dict[str, str]] = {
    "mv_en": {
        "task": "title_mv",
        "lang": "en",
        "brief": (
            "StateVerge Music: original faith-touched quiet songs sung by the AI voices James-SV and "
            "Fiona-SV, set to real New York City footage, for rest, sleep and hard seasons. "
            "Write the YouTube title of one music video. Warm, specific and natural; "
            "searchable but never keyword-stuffed."
        ),
    },
    "mv_zh": {
        "task": "title_mv",
        "lang": "zh",
        "brief": (
            "StateVerge Music 国语: original Mandarin songs (James-SV / Fiona-SV) over New York City "
            "footage, healing, missing someone, growing up, companionship. Write the YouTube title of one "
            "music video in natural Mandarin: an emotional hook plus the song name. Do not stuff keywords."
        ),
    },
    "mv_pd": {
        "task": "title_mv",
        "lang": "en",
        "brief": (
            "StateVerge Public Domain Classic: AI-reimagined public-domain classical, hymn, folk and jazz "
            "pieces over New York City visuals, for studying, focus and rest. Write the YouTube title of one "
            "music video. Keep the original piece name recognisable."
        ),
    },
    "short_en": {
        "task": "title_short",
        "lang": "en",
        "brief": (
            "A vertical YouTube Short cut from the emotional peak of a music video; a Bible verse is burned "
            "into the video. Write a short, specific hook title that names the song."
        ),
    },
    "short_zh": {
        "task": "title_short",
        "lang": "zh",
        "brief": (
            "A vertical YouTube Short cut from the emotional peak of a Mandarin music video; a Bible verse is "
            "burned into the video. Write a short Mandarin hook title that names the song."
        ),
    },
    "nyc_long": {
        "task": "driving_video_title",
        "lang": "en",
        "brief": (
            "StateVerge NYC: real 4K New York City driving / city footage with calm music. Write one specific, "
            "searchable title for a long video. Use only the route, time of day and place names in the facts."
        ),
    },
    "nyc_short": {
        "task": "title_short",
        "lang": "en",
        "brief": (
            "A vertical YouTube Short of real New York City street / driving footage. Write a short, specific "
            "hook title that stays strictly within the facts given (do not invent streets, landmarks or events)."
        ),
    },
    "compilation": {
        "task": "title_compilation",
        "lang": "en",
        "brief": (
            "A long music compilation / playlist video (1-2 hours) of original StateVerge songs over New York "
            "City footage. Write one clear, searchable title that states the mood and length."
        ),
    },
}

_RULES = (
    "Return JSON only: {\"title\": \"...\"}. HARD RULE (overrides every style rule): if title_must_include is "
    "given, EVERY item must appear verbatim in the title. Other rules: at most {max_len} characters; use only "
    "the facts provided and never invent lyrics, places, events or claims; no emoji, no ALL CAPS, no "
    "clickbait, no hashtags unless required by title_must_include; do not copy or closely paraphrase any of "
    "recent_titles_do_not_reuse_phrasing; make it different in structure and wording from them."
    " Never pad with filler words (Clip, Moment, Experience, Journey, for Relaxation); do not mention sleep, relaxation or any theme unless it is in the facts. If few facts exist, a short plain title is better than padding."
)


class TitleGenerationError(RuntimeError):
    pass


_CJK = re.compile(r"[一-鿿]")


def known_titles(extra: Iterable[str] = ()) -> set[str]:
    """Every title already used on any channel (lowercased) plus caller-supplied ones."""
    seen = {t.strip().lower() for t in extra if t and t.strip()}
    try:
        with HISTORY_CSV.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("status") == "success" and (row.get("title") or "").strip():
                    seen.add(row["title"].strip().lower())
    except OSError:
        pass
    return seen


def generate_title(
    kind: str,
    facts: dict[str, Any],
    *,
    must_include: Iterable[str] = (),
    known: Iterable[str] = (),
    recent: Iterable[str] = (),
    max_len: int = 95,
    attempts: int = 3,
) -> str:
    spec = KINDS.get(kind)
    if not spec:
        raise TitleGenerationError(f"unknown title kind: {kind}")
    must = [m.strip() for m in must_include if m and m.strip()]
    seen = known_titles(known)
    payload: dict[str, Any] = {
        "kind": kind,
        "channel_brief": spec["brief"],
        "facts": facts,
        "recent_titles_do_not_reuse_phrasing": list(recent)[-15:],
    }
    if must:
        payload["title_must_include"] = must
    system = "You write YouTube titles. " + _RULES.replace("{max_len}", str(max_len))
    last_problem = "no response"
    for _ in range(attempts):
        res = ai_request(spec["task"], json.dumps(payload, ensure_ascii=False), system_hint=system)
        if not res.get("ok"):
            raise TitleGenerationError(
                f"OpenAI unavailable for {kind}: {res.get('error_type') or res.get('safe_message')}"
            )
        data = res.get("data")
        title = re.sub(r"\s+", " ", str(data.get("title") if isinstance(data, dict) else "")).strip().strip('"')
        problem = ""
        if not title:
            problem = "empty"
        elif len(title) > max_len:
            problem = f"longer than {max_len} characters"
        elif spec["lang"] == "zh" and not _CJK.search(title):
            problem = "must be written in Mandarin"
        elif [m for m in must if m.lower() not in title.lower()]:
            problem = "missing required terms: " + ", ".join(m for m in must if m.lower() not in title.lower())
        elif title.lower() in seen:
            problem = "identical to an existing title"
        if not problem:
            return title
        last_problem = problem
        payload["previous_title_rejected"] = title
        payload["previous_title_problem"] = problem
    raise TitleGenerationError(f"no valid {kind} title after {attempts} attempts ({last_problem})")


_BATCH_RULES = (
    "Return JSON only: {\"titles\": [{\"id\": \"...\", \"title\": \"...\"}, ...]} with exactly one entry per "
    "input item, same ids. For each item, EVERY string in its title_must_include must appear verbatim in its "
    "title. At most {max_len} characters per title; use only that item's facts and never invent lyrics, places, "
    "events or claims; no emoji, no ALL CAPS, no clickbait. Titles must differ from each other in structure and "
    "wording, and must not copy or closely paraphrase anything in recent_titles_do_not_reuse_phrasing."
    " Never pad with filler words (Clip, Moment, Experience, Journey, for Relaxation); do not mention sleep, relaxation or any theme unless it is in the facts. If few facts exist, a short plain title is better than padding."
)


def generate_titles_batch(
    kind: str,
    items: list[dict[str, Any]],
    *,
    known: Iterable[str] = (),
    recent: Iterable[str] = (),
    max_len: int = 95,
    rounds: int = 3,
) -> tuple[dict[str, str], dict[str, str]]:
    """Titles for many videos with one request per round (each item: id, facts, must_include).

    Every title is validated in code like generate_title(); items that fail are re-sent with the rejected
    title and the reason. Returns (titles_by_id, problems_by_id); nothing is invented for failed items.
    """
    spec = KINDS.get(kind)
    if not spec:
        raise TitleGenerationError(f"unknown title kind: {kind}")
    seen = known_titles(known)
    pending = {str(it["id"]): it for it in items}
    done: dict[str, str] = {}
    problems: dict[str, str] = {}
    feedback: dict[str, dict[str, str]] = {}
    system = "You write YouTube titles. " + _BATCH_RULES.replace("{max_len}", str(max_len))
    for _ in range(rounds):
        if not pending:
            break
        batch = []
        for vid, it in pending.items():
            row: dict[str, Any] = {"id": vid, "facts": it["facts"]}
            if it.get("must_include"):
                row["title_must_include"] = list(it["must_include"])
            row.update(feedback.get(vid, {}))
            batch.append(row)
        payload = {
            "kind": kind,
            "channel_brief": spec["brief"],
            "items": batch,
            "recent_titles_do_not_reuse_phrasing": list(recent)[-15:],
        }
        res = ai_request(spec["task"], json.dumps(payload, ensure_ascii=False), system_hint=system)
        if not res.get("ok"):
            raise TitleGenerationError(
                f"OpenAI unavailable for {kind}: {res.get('error_type') or res.get('safe_message')}"
            )
        data = res.get("data")
        returned = {
            str(r.get("id")): re.sub(r"\s+", " ", str(r.get("title") or "")).strip().strip('"')
            for r in ((data or {}).get("titles") or [] if isinstance(data, dict) else [])
            if isinstance(r, dict)
        }
        for vid in list(pending):
            it = pending[vid]
            must = [m.strip() for m in (it.get("must_include") or []) if m and m.strip()]
            title = returned.get(vid, "")
            problem = ""
            if not title:
                problem = "missing from response"
            elif len(title) > max_len:
                problem = f"longer than {max_len} characters"
            elif spec["lang"] == "zh" and not _CJK.search(title):
                problem = "must be written in Mandarin"
            elif [m for m in must if m.lower() not in title.lower()]:
                problem = "missing required terms: " + ", ".join(m for m in must if m.lower() not in title.lower())
            elif title.lower() in seen:
                problem = "identical to an existing title"
            if problem:
                problems[vid] = problem
                feedback[vid] = {"previous_title_rejected": title, "previous_title_problem": problem}
                continue
            done[vid] = title
            seen.add(title.lower())
            problems.pop(vid, None)
            del pending[vid]
    return done, problems
