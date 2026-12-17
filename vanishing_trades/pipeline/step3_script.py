"""Step 3 —— GPT-4o 生成纪录片旁白脚本。

输出结构化 JSON：标题 + 若干旁白段落（每段一句独立的解说），
方便后续 TTS 分段配音、字幕分句。中英文各生成一份。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from config import settings
from pipeline.log import get_logger
from pipeline.openai_client import chat_json

log = get_logger("step3_script")

_SCRIPT_MIN_RATIO = 0.85  # 低于目标字数比例时自动扩展

_SYSTEM_ZH = (
    "你是一位擅长讲述工业与社会变迁的纪录片编剧。"
    "你的旁白克制、有画面感、富有人文温度，避免煽情和口号。"
)
_SYSTEM_EN = (
    "You are a documentary writer who tells stories of vanishing trades and "
    "social change. Your narration is restrained, vivid, and humane—never "
    "sentimental or sloganistic."
)

_USER_TMPL_ZH = """为一部关于「{name}」这一正在消失的职业的短纪录片写旁白。

历史背景：{context}

要求：
- 旁白总时长约 {duration_min:.0f} 分钟，全文约 {word_target} 字（这是硬性目标，不要明显偏短）。
- 结构：开场钩子 → 这份工作的日常 → 它为何兴起 → 它为何消失 → 留下的回响。
- 拆成约 {segment_target} 个「段落」，每段 2-4 句完整、可独立朗读的解说词。
- 语言为简体中文。

只输出 JSON，格式：
{{"title": "一个吸引人的中文标题", "segments": ["第一段", "第二段", ...]}}"""

_USER_TMPL_EN = """Write the narration for a short documentary about "{name}", a vanishing trade.

Historical context: {context}

Requirements:
- Total length ~{duration_min:.0f} minutes of narration (~{word_target} words; do not fall short).
- Arc: opening hook -> the daily work -> why it rose -> why it vanished -> what it left behind.
- Break into ~{segment_target} segments; each segment is 2-4 complete sentences.
- Language: English.

Output JSON only, in this shape:
{{"title": "a compelling English title", "segments": ["segment one", "segment two", ...]}}"""

_SYSTEM_ZH_HISTORY = (
    "你是一位讲述过去时代的人文纪录片编剧。"
    "旁白克制、有画面感，像在给观众讲一段记忆，而非职业说明书。"
)
_SYSTEM_EN_HISTORY = (
    "You are a documentary writer who evokes past eras through memory and mood. "
    "Restrained, vivid, humane—never sentimental or sloganistic."
)

_USER_TMPL_ZH_HISTORY = """为一部「历史往事」题材短片写旁白。主题：{name}

时代与背景：{context}

要求：
- 旁白总时长约 {duration_min:.0f} 分钟，全文约 {word_target} 字（硬性目标，不要明显偏短）。
- 不要写成单一职业或工种说明；讲那个时代的人如何生活、什么曾经日常、什么已经远去。
- 画面将是公域老胶片片段，旁白不必与每一帧精确对应，注重氛围、细节与时代感。
- 结构：开场画面感 → 日常与细节 → 变化与转折 → 留下的痕迹与回响。
- 拆成约 {segment_target} 个段落，每段 2-4 句可独立朗读的解说词。
- 语言为简体中文。

只输出 JSON：
{{"title": "吸引人的中文标题", "segments": ["第一段", "第二段", ...]}}"""

_USER_TMPL_EN_HISTORY = """Write narration for a historical vignette short film. Theme: {name}

Era and background: {context}

Requirements:
- ~{duration_min:.0f} minutes of narration (~{word_target} words; do not fall short).
- Not a job description—evoke how people lived, what was ordinary, what faded away.
- Footage will be public-domain archival film; narration need not match every shot literally.
- Arc: vivid opening -> daily textures -> change -> what remains.
- ~{segment_target} segments, 2-4 sentences each.
- Language: English.

JSON only:
{{"title": "compelling title", "segments": ["...", ...]}}"""

_EXPAND_TMPL_ZH_HISTORY = """以下历史往事旁白过短（当前约 {current_units} 字，目标 {word_target} 字）。
请扩写时代细节、场景与情绪层次，保留好句子，输出完整 JSON。

当前 JSON：
{json_body}

只输出扩展后的 JSON。"""

_EXPAND_TMPL_ZH = """以下旁白过短（当前约 {current_units} 字，目标 {word_target} 字）。
请在保持主题与结构的前提下扩写，增加细节、场景与历史层次，合并输出完整 JSON。
不要删减已有好句子，可拆分或增补段落。

当前 JSON：
{json_body}

只输出扩展后的 JSON：{{"title": "...", "segments": [...]}}"""

_EXPAND_TMPL_EN_HISTORY = """Historical narration too short ({current_units} words; target {word_target}).
Expand with era detail and mood. Output full JSON only.

Current JSON:
{json_body}"""

_EXPAND_TMPL_EN = """The narration below is too short ({current_units} words; target {word_target}).
Expand with more detail, scenes, and historical context. Keep strong existing lines.
Output full JSON only.

Current JSON:
{json_body}

Output expanded JSON: {{"title": "...", "segments": [...]}}"""


def _script_path(trade: str, lang: str) -> Path:
    d = settings.processed_dir_for(trade)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"script_{lang}.json"


def _segment_target(word_target: int, lang: str) -> int:
    per = 50 if lang == "zh" else 55
    return max(28, word_target // per)


def _unit_count(text: str, lang: str) -> int:
    if lang == "zh":
        return len(re.sub(r"\s+", "", text))
    return len(re.findall(r"\b[\w']+\b", text))


def _total_units(segments: list[str], lang: str) -> int:
    return sum(_unit_count(s, lang) for s in segments)


def _parse_script(data: dict, name: str, lang: str) -> dict:
    segments = [s.strip() for s in data.get("segments", []) if s and s.strip()]
    if not segments:
        raise RuntimeError(f"脚本生成失败：{lang} 没有得到任何段落")
    return {
        "title": (data.get("title") or name).strip(),
        "lang": lang,
        "segments": segments,
    }


def _maybe_expand(
    script: dict,
    name: str,
    context: str,
    lang: str,
    word_target: int,
    content_mode: str = "trade",
) -> dict:
    min_units = int(word_target * _SCRIPT_MIN_RATIO)
    total = _total_units(script["segments"], lang)
    if total >= min_units:
        log.info("脚本长度 OK：%d / %d（%s）", total, word_target, lang)
        return script

    log.warning("脚本偏短 %d < %d，请求 GPT 扩写…", total, min_units)
    body = json.dumps(script, ensure_ascii=False, indent=2)
    if content_mode == "history":
        if lang == "zh":
            user = _EXPAND_TMPL_ZH_HISTORY.format(
                current_units=total, word_target=word_target, json_body=body,
            )
            system = _SYSTEM_ZH_HISTORY
        else:
            user = _EXPAND_TMPL_EN_HISTORY.format(
                current_units=total, word_target=word_target, json_body=body,
            )
            system = _SYSTEM_EN_HISTORY
    elif lang == "zh":
        user = _EXPAND_TMPL_ZH.format(
            current_units=total, word_target=word_target, json_body=body,
        )
        system = _SYSTEM_ZH
    else:
        user = _EXPAND_TMPL_EN.format(
            current_units=total, word_target=word_target, json_body=body,
        )
        system = _SYSTEM_EN
    data = chat_json(settings.script_model, system, user, temperature=0.7)
    expanded = _parse_script(data, name, lang)
    new_total = _total_units(expanded["segments"], lang)
    log.info("扩写后：%d 段，约 %d / %d（%s）", len(expanded["segments"]), new_total, word_target, lang)
    return expanded


def _generate_one(
    name: str, context: str, lang: str, content_mode: str = "trade",
) -> dict:
    duration_min = settings.target_duration / 60
    word_target = settings.target_word_count(lang)
    segment_target = _segment_target(word_target, lang)
    if content_mode == "history":
        if lang == "zh":
            system, tmpl = _SYSTEM_ZH_HISTORY, _USER_TMPL_ZH_HISTORY
        else:
            system, tmpl = _SYSTEM_EN_HISTORY, _USER_TMPL_EN_HISTORY
    elif lang == "zh":
        system, tmpl = _SYSTEM_ZH, _USER_TMPL_ZH
    else:
        system, tmpl = _SYSTEM_EN, _USER_TMPL_EN
    user = tmpl.format(
        name=name,
        context=context,
        duration_min=duration_min,
        word_target=word_target,
        segment_target=segment_target,
    )

    data = chat_json(settings.script_model, system, user, temperature=0.8)
    script = _parse_script(data, name, lang)
    return _maybe_expand(script, name, context, lang, word_target, content_mode)


def run(
    trade: str,
    name_zh: str,
    name_en: str,
    context: str,
    lang: str,
    force: bool = False,
    content_mode: str = "trade",
) -> dict[str, Path]:
    """根据 lang（zh / en / both）生成脚本，返回 {lang: 脚本文件路径}。"""
    langs = ["zh", "en"] if lang == "both" else [lang]
    out: dict[str, Path] = {}

    for lg in langs:
        path = _script_path(trade, lg)
        if path.exists() and not force:
            log.info("脚本已存在：%s", path.name)
            out[lg] = path
            continue

        name = name_zh if lg == "zh" else name_en
        log.info("用 %s 生成 %s 脚本（%s）：%s", settings.script_model, lg, content_mode, name)
        script = _generate_one(name, context, lg, content_mode)
        path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
        units = _total_units(script["segments"], lg)
        log.info(
            "脚本写入 %s（%d 段，约 %d 字/词，标题：%s）",
            path.name, len(script["segments"]), units, script["title"],
        )
        out[lg] = path

    return out


def load_script(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
