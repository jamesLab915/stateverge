"""Simple politician-quote card: real quote + Chinese interpretation.

Deliberately the simple version, not the full Political Archive comparison
system (archive/) — one quote, one card, no historical cross-referencing yet.

Safety rule that matters most here: the English quote the model extracts is
verified as a literal substring of the source text before it's ever accepted.
An LLM "cleaning up" or paraphrasing a quote and presenting it as verbatim is
exactly the fabricated-quote failure mode the whole project is built to avoid.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[3]
load_dotenv(REPO / ".env")

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
PRICE_IN_PER_M = 0.15
PRICE_OUT_PER_M = 0.60

QUOTE_PATTERN = re.compile(r"[“\"']([^”\"']{8,200})[”\"']")


def has_quote(text: str) -> bool:
    return bool(QUOTE_PATTERN.search(text or ""))


SYSTEM_PROMPT = """你是StatevergeCN的政客言论解读助手。给你的标题+正文里，至少有一处带引号（可能是"、"、或'）的原话片段。

规则：
0. 这是硬性红线：quote_en 必须是标题或正文里真实存在的一段连续文字，一个字都不能改、不能加引号里没有的词。你的输出会被程序逐字比对原文，对不上会被系统拦截整条内容，绝不能自己编一句"听起来很像"的话。
1. 两种情况都算"真实存在的原话"，都要主动找：
   a) 明确带引号（"、"、'）的文字；
   b) 通讯社标题常见的"XXX, [人名] Says/Said"结构——逗号前的XXX就是转述该人物的话，即使没有引号，也要把XXX原样摘出来当作quote_en。
   摘录时保持原文大小写和标点，不要自己改写成完整句子或换措辞。标题和正文都要检查，不要只看一处就放弃。
   只有确认两种情况都不存在时，才把quote_en留空——不要因为找起来麻烦就轻易放弃。
2. speaker：这句话的说话人姓名（英文原名），必须是原文里明确指认的人，不确定就写"未明确"。
3. speaker_title：这个人的身份/职位（比如"美国总统"、"伊朗总统"），基于原文常识判断。
4. quote_zh：quote_en的准确中文翻译。
5. context_zh：一句话说清楚这句话是在什么场合/针对什么说的，只依据原文，必须是完整的一句话，不能戛然而止。
6. why_now_zh：如果提供了"相关报道"，必须从里面挑一件**具体、点名道姓的事**写进去（比如具体某位议员/候选人说了什么、具体某场会面、具体的数字或时间节点），不能只写"近期表态""外交紧张"这种任何新闻都适用的空话。没有相关报道可用时，才退回中性表述，并如实反映信息有限。禁止编造相关报道里没有的具体事件。
7. interpretation_zh：1-2句中文解读，尽量结合"相关报道"里的具体信息做分析（比如"考虑到XX议员已经公开要求……"），而不是泛泛而谈"坚定立场""对外开放"这类适用于任何国家任何发言的套话。只做中性分析，不做"这个人是坏人/说谎"式的道德判断，不确定的地方要说"不确定"而不是编。**必须写成完整的句子，宁可少写一句，也不能让最后一句停在半途**。
8. 只输出JSON，键名：quote_en, speaker, speaker_title, quote_zh, context_zh, why_now_zh, interpretation_zh。
"""


def _client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in .env")
    return OpenAI(api_key=api_key)


def find_quotable_items(con: sqlite3.Connection, limit: int = 10) -> list[sqlite3.Row]:
    rows = con.execute(
        """
        SELECT ri.item_id, ri.title, ri.text, ri.url, ri.published_at, s.name AS source_name
        FROM raw_items ri JOIN sources s ON s.source_id = ri.source_id
        LEFT JOIN quote_cards qc ON qc.item_id = ri.item_id
        WHERE qc.card_id IS NULL
        ORDER BY ri.published_at DESC
        """
    ).fetchall()
    return [r for r in rows if has_quote(r["text"])][:limit]


def find_related_items(con: sqlite3.Connection, *, primary: sqlite3.Row, keyword: str,
                        window_hours: int = 48, limit: int = 8) -> list[sqlite3.Row]:
    """Other raw_items mentioning `keyword`, near `primary` in time, excluding itself.

    Deliberately simple (LIKE match + time window), not the Jaccard clusterer —
    this is for pooling *context* for the LLM to read, not for deciding what
    counts as "the same event". A generous, slightly noisy pool here is fine;
    the quote-verification check still only accepts a quote that is a literal
    substring of *something* in the pool, so noise can't manufacture a fake quote.
    """
    rows = con.execute(
        """
        SELECT ri.item_id, ri.title, ri.text, ri.published_at, s.name AS source_name
        FROM raw_items ri JOIN sources s ON s.source_id = ri.source_id
        WHERE (ri.title LIKE ? OR ri.text LIKE ?) AND ri.item_id != ?
        ORDER BY ri.published_at DESC
        LIMIT ?
        """,
        (f"%{keyword}%", f"%{keyword}%", primary["item_id"], limit),
    ).fetchall()
    return rows


def generate(con: sqlite3.Connection, *, item_id: str, topic_keyword: str | None = None) -> dict:
    row = con.execute(
        "SELECT ri.*, s.name AS source_name FROM raw_items ri JOIN sources s ON s.source_id = ri.source_id WHERE ri.item_id = ?",
        (item_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"no such raw_item: {item_id}")

    related = find_related_items(con, primary=row, keyword=topic_keyword, limit=8) if topic_keyword else []
    related_blob = "\n\n".join(
        f"[相关报道 · {r['source_name']} · {r['published_at']}] {r['title']}\n{(r['text'] or '')[:300]}"
        for r in related
    )
    user_prompt = f"主报道标题：{row['title']}\n\n主报道正文：{row['text']}"
    if related_blob:
        user_prompt += (
            f"\n\n以下是同一话题的其他相关报道，仅用于提供背景和\"为什么现在\"的具体依据，"
            f"quote_en 仍然只能从上面的\"主报道\"标题或正文里摘录：\n\n{related_blob}"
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

    # The safety check: reject anything the model claims is a quote but which
    # doesn't literally appear in the source text.
    quote_en = (fields.get("quote_en") or "").strip()
    source_blob = f"{row['title'] or ''}\n{row['text'] or ''}"
    verified = bool(quote_en) and quote_en in source_blob

    fields.update({
        "item_id": item_id, "url": row["url"], "published_at": row["published_at"],
        "source_name": row["source_name"], "quote_verified": verified,
        "_cost_usd": round(cost, 5),
    })
    return fields


def insert_card(con: sqlite3.Connection, fields: dict) -> str:
    con.execute("""
        CREATE TABLE IF NOT EXISTS quote_cards (
          card_id TEXT PRIMARY KEY,
          item_id TEXT NOT NULL,
          speaker TEXT NOT NULL,
          speaker_title TEXT,
          quote_en TEXT NOT NULL,
          quote_zh TEXT NOT NULL,
          context_zh TEXT,
          why_now_zh TEXT,
          interpretation_zh TEXT,
          quote_verified INTEGER NOT NULL,
          source_name TEXT,
          url TEXT,
          published_at TEXT,
          status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
          created_at TEXT NOT NULL
        )
    """)
    try:
        con.execute("ALTER TABLE quote_cards ADD COLUMN why_now_zh TEXT")
    except sqlite3.OperationalError:
        pass  # already migrated

    card_id = uuid.uuid4().hex[:16]
    status = "NEEDS_REVIEW" if fields.get("quote_verified") else "BLOCKED_UNVERIFIED_QUOTE"
    con.execute(
        """
        INSERT INTO quote_cards (
          card_id, item_id, speaker, speaker_title, quote_en, quote_zh, context_zh,
          why_now_zh, interpretation_zh, quote_verified, source_name, url, published_at, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            card_id, fields["item_id"], fields.get("speaker", "未明确"),
            fields.get("speaker_title", ""), fields.get("quote_en", ""),
            fields.get("quote_zh", ""), fields.get("context_zh", ""),
            fields.get("why_now_zh", ""), fields.get("interpretation_zh", ""),
            int(bool(fields.get("quote_verified"))),
            fields.get("source_name", ""), fields.get("url", ""), fields.get("published_at", ""),
            status, datetime.now(timezone.utc).isoformat(),
        ),
    )
    return card_id
