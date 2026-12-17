"""State race snapshot — V1 (zero new cost, no polling data source yet).

Separates two things that must never be conflated:
  - near_term_status: what recent NEWS COVERAGE says about the race
    ("media_narrative" — not a polling average, V1 has no poll feed).
  - historical_lean: the state's past election results/partisan lean —
    stable, pre-cutoff knowledge, safe for the LLM to state directly.

freshness_tier is computed here in Python from real `published_at`
timestamps of the matched evidence, never left to the model to self-report:
  A: most recent evidence <=7 days old  -> "近期报道显示..." allowed
  B: 8-30 days old                      -> "最近一次报道...（注明日期）" allowed
  C: >30 days old, or no evidence at all -> "近期无相关报道更新" is MANDATORY;
     the model is not allowed to claim anyone is "ahead".
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from dateutil import parser as dtparser
from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[3]
load_dotenv(REPO / ".env")

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
PRICE_IN_PER_M = 0.15
PRICE_OUT_PER_M = 0.60

RACE_TYPE_TERMS = {
    "senate": ("senate",),
    "governor": ("governor", "gubernatorial"),
    "house": ("house race", "congressional district", "house seat"),
}


def find_evidence(con: sqlite3.Connection, *, state: str, race_type: str, limit: int = 15) -> list[sqlite3.Row]:
    terms = RACE_TYPE_TERMS.get(race_type, (race_type,))
    like_state = f"%{state}%"
    rows = con.execute(
        """
        SELECT ri.title, ri.text, ri.published_at, ri.url, s.name AS source_name, s.tier
        FROM raw_items ri JOIN sources s ON ri.source_id = s.source_id
        WHERE ri.title LIKE ?
        ORDER BY ri.published_at DESC
        """,
        (like_state,),
    ).fetchall()
    matched = [r for r in rows if any(t.lower() in (r["title"] or "").lower() for t in terms)]
    return matched[:limit]


def compute_freshness(evidence: list[sqlite3.Row]) -> tuple[str, str]:
    """Returns (tier, data_as_of_iso_date). tier C + '' if no evidence."""
    dates = []
    for row in evidence:
        try:
            dt = dtparser.parse(row["published_at"])
            dates.append(dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))
        except Exception:  # noqa: BLE001
            continue
    if not dates:
        return "C", ""
    most_recent = max(dates)
    age_days = (datetime.now(timezone.utc) - most_recent).days
    data_as_of = most_recent.strftime("%Y-%m-%d")
    if age_days <= 7:
        return "A", data_as_of
    if age_days <= 30:
        return "B", data_as_of
    return "C", data_as_of


SYSTEM_PROMPT = """你是 StatevergeCN 的州选情快照助手。严格规则：

1. near_term_status（近期选情）只能来自下面提供的新闻证据原文，绝不能编造具体百分比/民调数字——我们V1没有接民调数据源，这里只是新闻叙事，不是民调平均。
2. near_term_status 的措辞必须严格按 freshness_tier 执行：
   - tier=A：可以写"近期报道显示……"
   - tier=B：必须写"最近一次相关报道（{data_as_of}）显示……"，把日期写清楚
   - tier=C：无论如何都不能说任何一方"领先"，必须写"近期无足够相关报道，暂不判断选情"
3. historical_lean（历史盘面）可以用你自己的知识回答该州过去几次大选（2024/2022/2020等）的实际结果和党派倾向，这是稳定的历史事实，允许直接回答。
4. candidate_r / candidate_d：只写证据中明确提到姓名的候选人，没提到就写"未在近期报道中确认"。
5. whats_new：为什么这场选举最近值得关注，一句话，基于证据。
6. 只输出JSON对象，键名精确为：candidate_r, candidate_d, near_term_status, historical_lean, whats_new。
"""


def _client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in .env")
    return OpenAI(api_key=api_key)


def generate(con: sqlite3.Connection, *, state: str, race_type: str) -> dict:
    evidence = find_evidence(con, state=state, race_type=race_type)
    tier, data_as_of = compute_freshness(evidence)

    evidence_blob = "\n\n".join(
        f"[{r['published_at']} · {r['source_name']}] {r['title']}\n{(r['text'] or '')[:300]}"
        for r in evidence
    ) or "（无近期相关报道）"

    user_prompt = (
        f"州：{state}\n选举类型：{race_type}\nfreshness_tier：{tier}\n"
        f"data_as_of：{data_as_of or '无数据'}\n\n新闻证据：\n{evidence_blob}"
    )

    client = _client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.3,
    )
    usage = resp.usage
    cost = 0.0
    if usage is not None:
        cost = (usage.prompt_tokens / 1_000_000 * PRICE_IN_PER_M
                + usage.completion_tokens / 1_000_000 * PRICE_OUT_PER_M)

    fields = json.loads(resp.choices[0].message.content or "{}")
    fields.update({
        "state": state, "race_type": race_type, "freshness_tier": tier,
        "data_as_of": data_as_of, "basis": "media_narrative", "_cost_usd": round(cost, 5),
    })
    return fields


BANNED_IF_TIER_C = ("领先", "落后", "占优", "胜出")


def lint(fields: dict) -> list[str]:
    problems = []
    if fields.get("freshness_tier") == "C":
        status = fields.get("near_term_status", "")
        if any(b in status for b in BANNED_IF_TIER_C) or "暂不判断" not in status:
            problems.append("tier_c_must_not_claim_leader")
    if fields.get("freshness_tier") == "B" and (fields.get("data_as_of") or "") not in (fields.get("near_term_status") or ""):
        problems.append("tier_b_missing_date_in_status")
    if re.search(r"\d+(\.\d+)?\s*%|\d+\s*个百分点", fields.get("near_term_status", "")):
        problems.append("fabricated_looking_percentage_in_narrative_only_field")
    return problems


def insert_snapshot(con: sqlite3.Connection, fields: dict, lint_problems: list[str]) -> str:
    import uuid
    snapshot_id = uuid.uuid4().hex[:16]
    now = datetime.now(timezone.utc).isoformat()
    con.execute(
        """
        INSERT INTO race_snapshots (
          snapshot_id, state, race_type, candidate_r, candidate_d, near_term_status,
          data_as_of, basis, freshness_tier, historical_lean, whats_new, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            snapshot_id, fields["state"], fields["race_type"],
            fields.get("candidate_r", ""), fields.get("candidate_d", ""),
            fields.get("near_term_status", ""), fields.get("data_as_of", ""),
            fields.get("basis", "media_narrative"), fields["freshness_tier"],
            fields.get("historical_lean", ""), fields.get("whats_new", ""),
            "NEEDS_LINT_FIX" if lint_problems else "NEEDS_REVIEW", now,
        ),
    )
    return snapshot_id
