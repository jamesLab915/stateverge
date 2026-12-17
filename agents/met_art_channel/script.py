"""OpenAI-backed script generation for an artwork.

Produces a structured package: an English title + artist (used to search The Met),
a Chinese narration suitable for TTS, and YouTube metadata + subtitle lines.
"""
from __future__ import annotations

import json
import re
from typing import Any

import requests

from .config import resolve_openai_api_key

OPENAI_URL = "https://api.openai.com/v1/chat/completions"

_SYSTEM = (
    "你是一个艺术史科普视频频道的编剧。给定一件世界名画的名称，"
    "输出严格的 JSON。要求：解说为简体中文、口语化、适合朗读，"
    "结构为【开场钩子 → 画作背景/作者 → 看点与细节 → 收尾金句】，"
    "信息要准确，不要编造不存在的事实。"
)


def _user_prompt(artwork: str, target_chars: int) -> str:
    return (
        f"名画名称：{artwork}\n\n"
        f"请输出 JSON，字段如下：\n"
        f'  "artwork_en": 英文画名,\n'
        f'  "artist": 作者英文名,\n'
        f'  "year": 创作年代(字符串),\n'
        f'  "met_query": 用于在大都会博物馆 API 搜索的英文关键词(作者名或英文画名),\n'
        f'  "narration": 中文解说全文(约 {target_chars} 字, 适合配音, 用自然段),\n'
        f'  "youtube_title": 吸引人的中文标题(≤40字),\n'
        f'  "description": YouTube 简介(2-3句中文 + 适当话题标签),\n'
        f'  "tags": 8-12 个中文/英文标签数组,\n'
        f'  "subtitle_lines": 把解说切成 8-16 条短句的数组(每条≤22字, 用于字幕),\n'
        f'  "thumbnail_title": 封面主标题(≤10字),\n'
        f'  "thumbnail_subtitle": 封面副标题(≤16字)\n'
        f"只返回 JSON，不要额外文字。"
    )


def _fallback(artwork: str, target_chars: int) -> dict[str, Any]:
    narration = (
        f"今天我们一起来看这幅《{artwork}》。\n\n"
        f"这是一件流传已久的经典作品。它的构图、光影与情绪，"
        f"在几百年后依然打动着无数观众。\n\n"
        f"请仔细观察画面中的细节：人物的神态、色彩的层次、以及画家想要传达的情感。"
        f"每一处笔触背后，都是创作者反复推敲的心血。\n\n"
        f"伟大的艺术之所以不朽，正因为它跨越时间，与每一个驻足的人对话。"
    )
    return {
        "artwork_en": artwork,
        "artist": "",
        "year": "",
        "met_query": artwork,
        "narration": narration,
        "youtube_title": f"名画解读：《{artwork}》",
        "description": f"一分钟读懂世界名画《{artwork}》。#名画 #艺术史 #油画",
        "tags": ["名画", "艺术史", "油画", "美术", "art", "painting"],
        "subtitle_lines": [s for s in re.split(r"[。！？\n]", narration) if s.strip()][:16],
        "thumbnail_title": artwork[:10],
        "thumbnail_subtitle": "世界名画解读",
        "_fallback": True,
    }


def generate_script(artwork: str, cfg: dict[str, Any]) -> dict[str, Any]:
    target = int(cfg.get("narration_target_chars", 380))
    key = resolve_openai_api_key()
    if not key:
        out = _fallback(artwork, target)
        out["_error"] = "openai_key_missing"
        return out

    body = {
        "model": str(cfg.get("openai_model") or "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": _user_prompt(artwork, target)},
        ],
        "temperature": 0.7,
        "max_tokens": 1600,
        "response_format": {"type": "json_object"},
    }
    try:
        r = requests.post(
            OPENAI_URL,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
        if r.status_code != 200:
            out = _fallback(artwork, target)
            out["_error"] = f"openai_http_{r.status_code}: {(r.text or '')[:200]}"
            return out
        content = (((r.json().get("choices") or [{}])[0]).get("message") or {}).get("content") or "{}"
        data = json.loads(content)
    except (requests.RequestException, ValueError, KeyError) as exc:
        out = _fallback(artwork, target)
        out["_error"] = f"{type(exc).__name__}: {exc}"
        return out

    data.setdefault("artwork_en", artwork)
    data.setdefault("met_query", data.get("artist") or data.get("artwork_en") or artwork)
    narration = (data.get("narration") or "").strip()
    if not narration:
        return {**_fallback(artwork, target), "_error": "empty_narration"}
    if not data.get("subtitle_lines"):
        data["subtitle_lines"] = [s for s in re.split(r"[。！？\n]", narration) if s.strip()][:16]
    data["input_name"] = artwork
    return data


# ---------------------------------------------------------------------------
# Long-form (12-15 min) — two-pass: outline, then per-section narration
# ---------------------------------------------------------------------------

_LF_SYSTEM = (
    "你是中文艺术史科普长视频频道《名作背后》的编剧。语言为简体中文、口语化、"
    "信息准确、不编造。讲解要有画面感，引导观众观察具体细节。只返回严格 JSON。"
)


def _chat_json(key: str, model: str, system: str, user: str, max_tokens: int) -> dict[str, Any] | None:
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.7,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        r = requests.post(
            OPENAI_URL,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=body,
            timeout=150,
        )
        if r.status_code != 200:
            return {"_error": f"http_{r.status_code}: {(r.text or '')[:160]}"}
        content = (((r.json().get("choices") or [{}])[0]).get("message") or {}).get("content") or "{}"
        return json.loads(content)
    except (requests.RequestException, ValueError, KeyError) as exc:
        return {"_error": f"{type(exc).__name__}: {exc}"}


def _lf_outline_prompt(artwork: str, sections: int) -> str:
    return (
        f"名画：{artwork}\n"
        f"请规划一期 12-15 分钟的解说长视频大纲，输出 JSON：\n"
        f'  "artwork_en", "artist", "year", "museum"(现藏博物馆中文名),\n'
        f'  "met_query"(英文搜索词),\n'
        f'  "youtube_title"(套用公式《作品名》：[意外角度] | 名作背后, ≤40字),\n'
        f'  "hook"(100字开场钩子),\n'
        f'  "highlights"(3条本集看点, 每条≤20字),\n'
        f'  "tags"(10-14个标签),\n'
        f'  "thumbnail_title"(≤10字), "thumbnail_subtitle"(≤16字),\n'
        f'  "sections": {sections}个对象的数组, 每个含 "title"(章节标题,如 作品背景/细节解读/历史影响),'
        f' "beat"(这一章要讲什么的一句话), "image_hint"(这一章最适合展示的画面, 如 整幅/面部特写/背景风景/手部/签名);\n'
        f"章节顺序：开场→作品与时代背景→艺术家→2-3段细节解读→历史影响与争议→总结升华。只返回 JSON。"
    )


def _lf_section_prompt(artwork: str, outline: dict[str, Any], idx: int, total: int, per_chars: int) -> str:
    sec = outline["sections"][idx]
    prev_titles = "、".join(s.get("title", "") for s in outline["sections"][:idx]) or "无"
    return (
        f"名画《{artwork}》（{outline.get('artist','')}，{outline.get('year','')}）。\n"
        f"这是长视频的第 {idx + 1}/{total} 章：「{sec.get('title','')}」。\n"
        f"本章要点：{sec.get('beat','')}\n"
        f"前面已讲：{prev_titles}\n"
        f"请写这一章的解说正文，约 {per_chars} 字，简体中文、口语化、可直接配音、信息准确、"
        f"不要重复前面章节、不要出现“第X章/本章”等字样、自然衔接。\n"
        f'返回 JSON：{{"narration": "...", "subtitle_lines": ["短句", ...每条≤22字]}}。只返回 JSON。'
    )


def generate_longform_script(artwork: str, cfg: dict[str, Any]) -> dict[str, Any]:
    sections_n = int(cfg.get("longform_sections", 8))
    per_chars = int(cfg.get("longform_section_chars", 380))
    model = str(cfg.get("openai_model") or "gpt-4o-mini")
    key = resolve_openai_api_key()
    if not key:
        base = _fallback(artwork, per_chars)
        base["_error"] = "openai_key_missing"
        base["mode"] = "long"
        base["sections"] = [{"title": "解说", "narration": base["narration"], "subtitle_lines": base["subtitle_lines"], "image_hint": "整幅"}]
        return base

    outline = _chat_json(key, model, _LF_SYSTEM, _lf_outline_prompt(artwork, sections_n), 1800)
    if not outline or outline.get("_error") or not isinstance(outline.get("sections"), list):
        base = _fallback(artwork, per_chars)
        base["_error"] = (outline or {}).get("_error", "outline_failed")
        base["mode"] = "long"
        base["sections"] = [{"title": "解说", "narration": base["narration"], "subtitle_lines": base["subtitle_lines"], "image_hint": "整幅"}]
        return base

    outline["sections"] = outline["sections"][:sections_n]
    total = len(outline["sections"])
    for i in range(total):
        body = _chat_json(key, model, _LF_SYSTEM, _lf_section_prompt(artwork, outline, i, total, per_chars), 1200)
        sec = outline["sections"][i]
        narration = ((body or {}).get("narration") or "").strip()
        if not narration:
            narration = f"{sec.get('title','')}。{sec.get('beat','')}"
        sec["narration"] = narration
        subs = (body or {}).get("subtitle_lines") or [s for s in re.split(r"[，。！？\n]", narration) if s.strip()]
        sec["subtitle_lines"] = [str(x).strip() for x in subs if str(x).strip()]

    full_narration = "\n\n".join(s["narration"] for s in outline["sections"])
    outline["mode"] = "long"
    outline["input_name"] = artwork
    outline.setdefault("artwork_en", artwork)
    outline.setdefault("met_query", outline.get("artist") or outline.get("artwork_en") or artwork)
    outline["narration"] = full_narration
    outline["total_chars"] = len(full_narration)
    # back-compat fields for metadata builder
    outline["description"] = outline.get("hook") or ""
    return outline
