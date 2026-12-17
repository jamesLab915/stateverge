"""Deterministic curriculum coach.

This module has no HTTP client. Paid model calls are not implemented.
"""

from __future__ import annotations

import os
from pathlib import Path

from academy.curriculum import published_lessons
from academy.db import ROOT


def ai_stop_active() -> bool:
    if os.environ.get("ACADEMY_AI_ENABLED", "1").strip() == "0":
        return True
    return (ROOT / "var" / "AI_STOP").exists()


def reply(message: str, lang: str) -> dict[str, str]:
    """Return a local explanation. The student text is not stored by this function."""
    text = (message or "").strip()
    zh = lang != "en"
    if os.environ.get("ACADEMY_ALLOW_PAID_API", "").strip() == "1":
        return {
            "mode": "blocked",
            "reason": "paid_provider_not_built",
            "text": (
                "付费模型接口没有实现。这条消息没有发送到 Grok、OpenAI 或 Claude。"
                if zh
                else "The paid model adapter is not built. This message was not sent to Grok, OpenAI, or Claude."
            ),
        }
    if ai_stop_active():
        mode = "curriculum_only"
        reason = "ai_stopped"
        prefix = (
            "生成式模型已停止。下面只来自已发布课文。"
            if zh
            else "Generative models are stopped. The note below comes only from published lessons."
        )
    else:
        mode = "curriculum_only"
        reason = "local_curriculum"
        prefix = (
            "这是课文教练，不是 Grok。没有发出任何 API 请求。"
            if zh
            else "This is the curriculum coach, not Grok. No API request was sent."
        )
    lowered = text.lower()
    for lesson in published_lessons():
        for card in lesson["vocab"]:
            if card["en"].lower() in lowered or (card["zh"] and card["zh"] in text):
                body = (
                    f"{card['en']}：{card['zh']}。例句：{card['example_en']} {card['example_zh']}"
                    if zh
                    else f"{card['en']}: {card['zh']}. Example: {card['example_en']}"
                )
                return {"mode": mode, "reason": reason, "text": f"{prefix} {body}"}
    if any(word in lowered for word in ("plan", "计划", "复习", "review")):
        body = (
            "先完成今天计划里的已发布课文，再打开错题本。大纲日没有正文，不要把它当成已上课。"
            if zh
            else "Finish today's published lesson, then open the mistake list. Outline days have no lesson body."
        )
        return {"mode": mode, "reason": reason, "text": f"{prefix} {body}"}
    body = (
        "我只能解释已发布课文里的词和步骤。试试输入 hello、receipt、percent，或去错题本。"
        if zh
        else "I can explain words and steps from published lessons. Try hello, receipt, or percent, or open the mistake list."
    )
    return {"mode": mode, "reason": reason, "text": f"{prefix} {body}"}


def stop_file() -> Path:
    return ROOT / "var" / "AI_STOP"
