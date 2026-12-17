"""The actual classifier call. Cheap, structured, gpt-4o-mini — same model
and cost profile as every other LLM call in this pipeline (~$0.0002/event).

Deliberately asks separate small yes/no/score questions in one structured
call rather than one big "analyze this and decide" prompt, per the original
spec's "每个问题必须独立" rule — the separateness is enforced by the JSON
schema fields, not by making N separate API calls (that would just be N times
the cost for no real benefit at this model size).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[4]
load_dotenv(REPO / ".env")

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
PRICE_IN_PER_M = 0.15
PRICE_OUT_PER_M = 0.60

EVENT_TYPES = (
    "election", "white_house", "congress", "court", "economy", "foreign_policy",
    "immigration", "technology", "crime", "disaster", "business", "other",
)

SYSTEM_PROMPT = """你是StatevergeCN的选题分级助手。StatevergeCN定位："看懂正在发生的美国"——面向中文读者解释美国热点，不是新闻搬运号。

给你一个事件的标题+已收录的相关报道，请回答这些独立问题：

1. is_relevant (true/false)：这件事跟"美国正在发生的事/美国政治/美国社会/AI科技/商业/历史档案"相关吗？
2. is_us_hot_topic (true/false)：是不是美国当下真正的热点（不是地方琐事）？
3. is_breaking (true/false)：是不是突发/新进展，而不是几天前的旧闻重复？
4. is_duplicate (true/false)：是不是跟我们已经做过的内容高度重复，没有新增信息？
5. needs_second_source (true/false)：目前信源是否单一、需要等第二信源交叉确认？
6. contains_unverified_claim (true/false)：核心信息是否包含尚未证实的说法？
7. event_type：从这些里选一个：election, white_house, congress, court, economy, foreign_policy, immigration, technology, crime, disaster, business, other
8. importance：0-10分，这件事本身的重要程度（不考虑中文受众）
9. cn_audience_value：0-10分，这件事对中文读者的价值——是否能帮读者理解美国、是否有解释空间，纯美国本地八卦打低分，制度性/政策性/跨国影响的打高分
10. original_angle_available：0-10分，StatevergeCN能不能做出区别于简单翻译的原创角度（背景/历史对比/中国读者视角）
11. suitable_for_video：true/false，这个题材是否适合做成短视频而不只是文字
12. suitable_for_thread：true/false，这个题材信息量是否大到需要做成Thread而不是单条
13. confidence：0-1，你对以上判断的整体把握程度
14. suggested_angle_zh：一句话建议StatevergeCN应该从什么角度切入，不是泛泛而谈
15. reason_zh：一句话说明给出这个重要性/价值评分的理由

只输出JSON，键名用上面的英文字段名。
"""


def ask(*, title: str, evidence_blob: str) -> dict:
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    t0 = time.monotonic()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"标题：{title}\n\n相关报道：\n{evidence_blob or '(暂无更多相关报道)'}"},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
        timeout=float(os.environ.get("TOPIC_BRAIN_TIMEOUT", "15")),
    )
    latency_ms = int((time.monotonic() - t0) * 1000)

    usage = resp.usage
    cost = 0.0
    if usage is not None:
        cost = (usage.prompt_tokens / 1_000_000 * PRICE_IN_PER_M
                + usage.completion_tokens / 1_000_000 * PRICE_OUT_PER_M)

    fields = json.loads(resp.choices[0].message.content or "{}")
    fields["_latency_ms"] = latency_ms
    fields["_cost_usd"] = round(cost, 6)
    fields["_model"] = MODEL
    return fields
