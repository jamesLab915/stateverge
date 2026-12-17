"""脚本生成：优先 Claude（Anthropic），未配置 ANTHROPIC_API_KEY 时回退 OpenAI。"""
import json
import os
import re

import requests

from config import (
    ANTHROPIC_API_KEY,
    CHARS_PER_MINUTE,
    CLAUDE_MODEL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)

SYSTEM_PROMPT = """你是一位中文艺术解说频道《名作背后》的首席撰稿人。

解说风格：
- 像讲故事一样，完全不用艺术圈行话
- 每句话都要让普通观众听懂
- 有悬念感，让人想继续听下去
- 偶尔用现代比喻拉近距离
- 语气：智识但不高冷，像博学的朋友在聊天

脚本结构（严格用【】标注每段标题）：

【开场钩子】约100字
用一个令人意外的问题或事实开场，制造悬念

【作品背景】约200字
时代背景、艺术家的处境、为何创作这件作品

【细节解读】约300字
至少解读3个具体细节，每个细节讲清楚"为什么这很不寻常"

【历史影响】约200字
这件作品如何改变了艺术史，为何现在还这么重要

【金句收尾】约50字
一句让人回味的话结束全集

总字数850-900字。只输出脚本正文，不要任何其他说明。"""


def _user_prompt(artwork_cn, artist, year, museum):
    return (
        f"请为《名作背后》生成解说脚本。\n"
        f"作品：{artwork_cn}\n艺术家：{artist}\n年代：{year}\n现藏：{museum}"
    )


def _via_claude(artwork_cn, artist, year, museum) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _user_prompt(artwork_cn, artist, year, museum)}],
    )
    return message.content[0].text


def _via_openai(artwork_cn, artist, year, museum) -> str:
    body = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _user_prompt(artwork_cn, artist, year, museum)},
        ],
        "temperature": 0.7,
        "max_tokens": 1600,
    }
    r = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
        json=body,
        timeout=120,
    )
    r.raise_for_status()
    return (((r.json().get("choices") or [{}])[0]).get("message") or {}).get("content") or ""


def generate_script(artwork_cn: str, artist: str, year: str, museum: str) -> dict:
    cache_path = f"./cache/scripts/{artwork_cn}.json"
    os.makedirs("./cache/scripts", exist_ok=True)
    if os.path.exists(cache_path):
        print("  ✓ 使用缓存脚本")
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)

    if ANTHROPIC_API_KEY:
        engine = "claude"
        full_text = _via_claude(artwork_cn, artist, year, museum)
    elif OPENAI_API_KEY:
        engine = "openai"
        print("  ⚠ 未配置 ANTHROPIC_API_KEY，回退使用 OpenAI 生成脚本")
        full_text = _via_openai(artwork_cn, artist, year, museum)
    else:
        raise RuntimeError("缺少 ANTHROPIC_API_KEY 与 OPENAI_API_KEY，无法生成脚本")

    sections = {}
    parts = re.split(r"【(.*?)】", full_text)
    for i in range(1, len(parts), 2):
        if i + 1 < len(parts):
            sections[parts[i].strip()] = parts[i + 1].strip()

    plain_text = re.sub(r"【.*?】", "", full_text).strip()
    char_count = len(plain_text.replace(" ", "").replace("\n", ""))
    estimated_minutes = char_count / CHARS_PER_MINUTE

    result = {
        "engine": engine,
        "full_text": full_text,
        "plain_text": plain_text,
        "sections": sections,
        "char_count": char_count,
        "estimated_minutes": round(estimated_minutes, 1),
    }
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result
