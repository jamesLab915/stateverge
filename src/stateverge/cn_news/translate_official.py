"""Direct translation of Tier-1 official source content (White House, agencies).

Deliberately NOT the interpretation pipeline: no heat score gate, no fact-
check-vs-source step (the source IS the primary document), no CN_CONTEXT.
Just an accurate Chinese rendering of what the government itself said, with
a one-line note on why it matters. Lower hallucination risk than synthesis,
so a straight translation prompt is enough.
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

CEREMONIAL_PATTERNS = (
    r"\bDay,?\s*20\d\d\b", r"\bWeek,?\s*20\d\d\b", r"\bMonth,?\s*20\d\d\b",
    r"Anniversary of", r"Recognition Day", r"Constitution Day",
    r"^National .+ Day$", r"^National .+ Week$", r"^National .+ Month$",
    r"^In Honor of", r"^Commemorating",
)


def is_ceremonial(title: str) -> bool:
    return any(re.search(p, title or "", re.IGNORECASE) for p in CEREMONIAL_PATTERNS)


POLICY_SYSTEM_PROMPT = """你是StatevergeCN的官方文件翻译助手。这是白宫/联邦机构发布的政策类官方原文，不是新闻报道。

规则：
1. 只做准确翻译+一句话说明"这份文件实际做了什么"，不做立场解读、不做"这意味着"式分析——这是原始政策文件，不是解读产品。事实边界不能突破，不能添加原文没有的判断。
2. 翻译风格要"说人话"：彻底摆脱"根据XX法律赋予总统的权力……"这种翻译腔和公文腔，用中国读者刷手机时会顺着读下去的自然口语中文，可以有StatevergeCN自己轻松一点的语气个性，但不能扭曲原意、不能拿严肃话题开玩笑。
3. title_zh：标题可以比逐字直译更口语化、更有网感，但不能失真。
4. summary_zh：2-3句话说清楚这份文件具体做了什么（谁、干了啥、影响谁），像跟朋友转述新闻一样自然，只依据提供的原文。
5. 只输出JSON，键名：title_zh, summary_zh。

风格参考（只学说话方式，不要套用其中任何具体内容/事实）：

原文标题：Further Ensuring Affordable Beef for the American Consumer
翻译腔（不要这样）：进一步确保美国消费者能够负担得起的牛肉
人话版（要这样）：牛肉太贵？总统又出手了

原文标题：Declaring a National Emergency to Secure the United States Bulk-Power System
翻译腔（不要这样）：根据美国宪法和相关法律赋予总统的权力，宣布国家紧急状态以保护美国的大宗电力系统
人话版（要这样）：美国电网安全告急，总统直接宣布进入国家紧急状态

summary也是同理，用"说白了就是……"这种大白话过渡，而不是逐句翻译法律条文。
"""

JUDICIAL_SYSTEM_PROMPT = """你是StatevergeCN的官方文件翻译助手。这是司法部/检察机关发布的刑事案件通稿原文。

规则：
1. 只做准确、中性、平实的翻译，绝对不能有任何调侃、俏皮或情绪化措辞——这类内容涉及具体当事人和刑事指控（可能包括性犯罪、涉未成年人案件等），必须保持严肃克制。
2. title_zh：标题的准确中文翻译，平实陈述。
3. summary_zh：2-3句话概括案件事实（谁、被控/被判什么、量刑），只依据提供的原文，不做评论。
4. 只输出JSON，键名：title_zh, summary_zh。
"""

# Which source_ids get the livelier "人话" policy style vs strictly neutral judicial style.
JUDICIAL_SOURCE_IDS = {"doj_rss"}

SOURCE_LABEL = {
    "whitehouse_actions_rss": "白宫官方文件",
    "federal_register_rss": "联邦公报",
    "state_dept_rss": "国务院通报",
    "dhs_rss": "国土安全部通报",
    "doj_rss": "司法部通报",
    "treasury_rss": "财政部通报",
}


def _client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in .env")
    return OpenAI(api_key=api_key)


def translate(con: sqlite3.Connection, *, item_id: str) -> dict:
    row = con.execute(
        """
        SELECT ri.*, s.source_id AS src_id, s.name AS src_name FROM raw_items ri
        JOIN sources s ON s.source_id = ri.source_id
        WHERE ri.item_id = ?
        """,
        (item_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"no such raw_item: {item_id}")

    is_judicial = row["src_id"] in JUDICIAL_SOURCE_IDS
    system_prompt = JUDICIAL_SYSTEM_PROMPT if is_judicial else POLICY_SYSTEM_PROMPT
    source_label = SOURCE_LABEL.get(row["src_id"], row["src_name"])

    user_prompt = f"标题：{row['title']}\n\n原文摘要：{row['text'] or '(无正文摘要，仅标题)'}"

    client = _client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2 if is_judicial else 0.6,
    )
    usage = resp.usage
    cost = 0.0
    if usage is not None:
        cost = (usage.prompt_tokens / 1_000_000 * PRICE_IN_PER_M
                + usage.completion_tokens / 1_000_000 * PRICE_OUT_PER_M)

    fields = json.loads(resp.choices[0].message.content or "{}")
    fields.update({
        "item_id": item_id, "title_en": row["title"], "url": row["url"],
        "published_at": row["published_at"], "source_label": source_label,
        "is_judicial": is_judicial, "_cost_usd": round(cost, 5),
    })
    return fields


def insert_translation(con: sqlite3.Connection, fields: dict) -> str:
    con.execute("""
        CREATE TABLE IF NOT EXISTS official_translations (
          translation_id TEXT PRIMARY KEY,
          item_id TEXT NOT NULL,
          title_en TEXT NOT NULL,
          title_zh TEXT NOT NULL,
          summary_zh TEXT NOT NULL,
          source_label TEXT NOT NULL DEFAULT '白宫官方文件',
          url TEXT,
          published_at TEXT,
          status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
          created_at TEXT NOT NULL
        )
    """)
    # migration for tables created before source_label existed
    try:
        con.execute("ALTER TABLE official_translations ADD COLUMN source_label TEXT NOT NULL DEFAULT '白宫官方文件'")
    except sqlite3.OperationalError:
        pass

    tid = uuid.uuid4().hex[:16]
    con.execute(
        """
        INSERT INTO official_translations
          (translation_id, item_id, title_en, title_zh, summary_zh, source_label, url, published_at, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'NEEDS_REVIEW', ?)
        """,
        (tid, fields["item_id"], fields["title_en"], fields.get("title_zh", ""),
         fields.get("summary_zh", ""), fields.get("source_label", "白宫官方文件"),
         fields.get("url", ""), fields.get("published_at", ""),
         datetime.now(timezone.utc).isoformat()),
    )
    return tid
