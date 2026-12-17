"""Phase 3 — LLM summarize / background / CN-context interpretation.

One call per event, only for events already at READY_FOR_LLM (heat >= 60).
Strict separation is enforced in the prompt, not just hoped for: the model
must ground WHAT_IS_CONFIRMED only in the pasted source text, and must
explicitly reason WHAT_EXISTED_BEFORE -> WHAT_ACTUALLY_CHANGED ->
WHAT_DID_NOT_CHANGE before it's allowed to call anything "new".
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[3]
load_dotenv(REPO / ".env")

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
# Best-effort per-token pricing (USD / 1M tokens) — verify against the current
# OpenAI pricing page before trusting this for real budget enforcement.
PRICE_IN_PER_M = 0.15
PRICE_OUT_PER_M = 0.60

FIELDS = (
    "WHAT_HAPPENED", "WHAT_IS_CONFIRMED", "WHAT_EXISTED_BEFORE",
    "WHAT_ACTUALLY_CHANGED", "WHAT_DID_NOT_CHANGE", "WHY_IT_MATTERS",
    "CN_CONTEXT", "WHAT_TO_WATCH_NEXT", "SOURCE_EVIDENCE", "CONFIDENCE",
)

SYSTEM_PROMPT = """你是 StatevergeCN 的事实核查+背景分析助手，服务对象是关心美国时事的中文读者。

硬性规则：
1. WHAT_IS_CONFIRMED 只能写下面提供的原始信源文本里明确出现的内容，不能推测或补充信源没说的信息。
2. 在判断"这是不是真正的变化"之前，必须先诚实回答 WHAT_EXISTED_BEFORE（这件事之前的状态/安排是什么，如果信源没提供足够信息判断，就明确说"信源未提供，无法判断"，不要编造）。
3. WHAT_ACTUALLY_CHANGED 必须是相对 WHAT_EXISTED_BEFORE 的真实变化——旧协议续签、重新包装、扩大/缩小规模、纯政治表态，都不算"新政策"，要如实指出。
4. WHAT_DID_NOT_CHANGE 用来防止过度解读标题党，明确写出哪些部分其实没变。
5. CN_CONTEXT 是你的解读/类比，必须让中文读者一眼看出这是分析而非事实，避免绝对化的政治判断措辞（不用"这证明美国将要..."，改用"这可能意味着...""从…角度看..."）。
6. CONFIDENCE 只能是 "low" / "medium" / "high" 三档之一：单一信源或信源之间有矛盾 = low；多个独立信源但缺官方确认 = medium；有官方文件/官方账号确认 = high。
7. 只输出一个JSON对象，键名必须精确是：WHAT_HAPPENED, WHAT_IS_CONFIRMED, WHAT_EXISTED_BEFORE, WHAT_ACTUALLY_CHANGED, WHAT_DID_NOT_CHANGE, WHY_IT_MATTERS, CN_CONTEXT, WHAT_TO_WATCH_NEXT, SOURCE_EVIDENCE, CONFIDENCE。
8. 除 SOURCE_EVIDENCE（列出信源名称+要点）外，其余字段全部用中文回答。
"""


def _client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in .env")
    return OpenAI(api_key=api_key)


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def today_spend(con: sqlite3.Connection) -> float:
    row = con.execute("SELECT usd_spent FROM llm_spend WHERE day = ?", (_today(),)).fetchone()
    return float(row["usd_spent"]) if row else 0.0


def _record_spend(con: sqlite3.Connection, usd: float) -> None:
    con.execute(
        """
        INSERT INTO llm_spend (day, usd_spent, calls_made) VALUES (?, ?, 1)
        ON CONFLICT(day) DO UPDATE SET usd_spent = usd_spent + excluded.usd_spent, calls_made = calls_made + 1
        """,
        (_today(), usd),
    )


def build_source_evidence(con: sqlite3.Connection, event_id: str) -> str:
    rows = con.execute(
        """
        SELECT ri.title, ri.text, ri.author, ri.published_at, ri.url, s.name AS source_name, s.tier
        FROM raw_items ri JOIN sources s ON ri.source_id = s.source_id
        WHERE ri.event_id = ?
        ORDER BY s.tier ASC, ri.published_at ASC
        """,
        (event_id,),
    ).fetchall()
    blocks = []
    for r in rows[:12]:  # cap context size
        blocks.append(
            f"[Tier{r['tier']} · {r['source_name']}] {r['title']}\n{(r['text'] or '')[:400]}\n({r['url']})"
        )
    return "\n\n".join(blocks)


def summarize_event(con: sqlite3.Connection, *, event_id: str, title: str,
                     soft_limit: float, hard_stop: float) -> dict | None:
    spent = today_spend(con)
    if spent >= hard_stop:
        return {"_blocked": True, "reason": f"hard_stop_reached (${spent:.2f} >= ${hard_stop})"}

    evidence = build_source_evidence(con, event_id)
    if not evidence.strip():
        return {"_blocked": True, "reason": "no_source_text_available"}

    user_prompt = f"事件标题：{title}\n\n原始信源材料：\n{evidence}"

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
    _record_spend(con, cost)

    raw = resp.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {"_blocked": True, "reason": "json_parse_failed", "_raw": raw[:500]}

    parsed["_cost_usd"] = round(cost, 5)
    parsed["_soft_limit_warning"] = (spent + cost) >= soft_limit
    return parsed
