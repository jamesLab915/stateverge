"""OpenAI 客户端薄封装，集中处理鉴权与 JSON 解析。"""

from __future__ import annotations

import json
from typing import Any

from config import settings
from pipeline.log import get_logger

log = get_logger("openai")


def get_client():
    if not settings.openai_api_key:
        raise RuntimeError("未设置 OPENAI_API_KEY 环境变量。")
    try:
        from openai import OpenAI  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("缺少 openai 库，请 `pip install -r requirements.txt`") from exc
    return OpenAI(api_key=settings.openai_api_key)


def chat_json(
    model: str,
    system: str,
    user: str,
    temperature: float = 0.7,
) -> dict[str, Any]:
    """调用 chat completions 并强制返回 JSON 对象。"""
    client = get_client()
    resp = client.chat.completions.create(
        model=model,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    content = resp.choices[0].message.content or "{}"
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        log.error("模型返回的不是合法 JSON：%s", content[:500])
        raise RuntimeError("模型返回非 JSON 内容") from exc
