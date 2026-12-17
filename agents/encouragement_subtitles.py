"""Gentle encouragement subtitles — not lyrics."""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENCOURAGEMENT_LINES_EN = [
    "Keep going.",
    "Your story is not finished.",
    "The road feels long.",
    "But you are still moving.",
    "One day,",
    "you will thank yourself",
    "for not quitting.",
    "Even here,",
    "there is hope.",
    "The light still shines.",
    "Even in the darkest night.",
    "Nobody noticed.",
    "But you kept going.",
    "Some chapters hurt.",
    "Keep reading.",
    "You are closer",
    "than you think.",
    "Rest is not failure.",
    "It is part of the journey.",
    "Grace meets you",
    "where strength runs out.",
    "Breathe.",
    "You are still here.",
    "Small steps count.",
    "Tomorrow can be softer.",
    "You are not alone in this.",
    "Hold on to the quiet hope.",
    "This season will pass.",
    "You are worth the wait.",
]

SLEEP_LINES_EN = [
    "Rest now.",
    "You are safe.",
    "Let the night be quiet.",
    "Let your heart breathe.",
    "You did enough today.",
    "Peace is allowed.",
    "Grace is still here.",
    "Even in silence.",
    "Breathe slowly.",
    "Nothing more is required.",
    "The day is complete.",
    "Sleep can come.",
    "You are held.",
    "Quiet is healing.",
    "Tomorrow can wait.",
]

ENCOURAGEMENT_LINES_ZH = [
    "继续走。",
    "你的故事还没写完。",
    "路很长，",
    "但你还在往前走。",
    "有一天，",
    "你会感谢",
    "没有放弃的自己。",
    "即使在这里，",
    "仍有希望。",
    "光还在亮着。",
    "即使在最深的夜里。",
    "休息不是失败。",
    "它也是旅程的一部分。",
    "恩典在你",
    "力气用尽的地方相遇。",
]


@dataclass
class SubtitleCue:
    start: float
    end: float
    text: str


def _fmt_srt_ts(secs: float) -> str:
    secs = max(0.0, secs)
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    ms = int(round((secs - int(secs)) * 1000))
    if ms == 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass_ts(secs: float) -> str:
    secs = max(0.0, secs)
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    cs = int(round((secs - int(secs)) * 100))
    if cs == 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def _group_lines(lines: list[str], *, rng: random.Random) -> list[str]:
    """Join short lines into display blocks (1-3 lines)."""
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        take = rng.choice([1, 1, 2, 3])
        chunk = lines[i : i + take]
        blocks.append("\\N".join(chunk))
        i += take
    return blocks


def _subtitle_intervals(cfg: dict[str, Any], *, mode: str) -> tuple[float, float, float, float]:
    if mode == "mix_30m":
        return 20.0, 40.0, 4.0, 8.0
    if mode in ("sleep_2h", "sleep"):
        return 60.0, 120.0, 5.0, 10.0
    lo = float(cfg.get("subtitle_interval_min_sec") or 8)
    hi = float(cfg.get("subtitle_interval_max_sec") or 15)
    return lo, hi, 3.5, 6.5


def _line_pool(cfg: dict[str, Any], *, mode: str) -> list[str]:
    lang = str(cfg.get("subtitle_language") or "en").lower()
    if mode in ("sleep_2h", "sleep"):
        base = list(SLEEP_LINES_EN)
    else:
        base = list(ENCOURAGEMENT_LINES_EN)
    if lang in ("zh", "zh-cn", "bilingual"):
        if lang == "bilingual":
            zh = ENCOURAGEMENT_LINES_ZH if mode not in ("sleep_2h", "sleep") else SLEEP_LINES_EN
            return [f"{a}\\N{b}" for a, b in zip(base, zh)]
        return list(ENCOURAGEMENT_LINES_ZH)
    return base


def generate_cues(
    duration_sec: float,
    cfg: dict[str, Any],
    *,
    rng: random.Random | None = None,
    skip_until: float = 0.0,
    mode: str = "single",
) -> list[SubtitleCue]:
    """Place encouragement cues; interval depends on duration mode."""
    r = rng or random.Random()
    lo, hi, hold_lo, hold_hi = _subtitle_intervals(cfg, mode=mode)
    pool = _line_pool(cfg, mode=mode)

    r.shuffle(pool)
    blocks = _group_lines(pool, rng=r)
    if mode in ("sleep_2h", "sleep"):
        blocks = [b if "\\N" in b else b for b in blocks]

    cues: list[SubtitleCue] = []
    t = max(skip_until, 0.0)
    bi = 0
    while t < duration_sec - 3.0 and bi < len(blocks) * 4:
        gap = r.uniform(lo, hi)
        t += gap
        if t >= duration_sec - 2.0:
            break
        hold = r.uniform(hold_lo, min(hold_hi, duration_sec - t - 1.0))
        cues.append(SubtitleCue(start=t, end=min(duration_sec, t + hold), text=blocks[bi % len(blocks)]))
        bi += 1
        if bi % len(blocks) == 0:
            r.shuffle(pool)
            blocks = _group_lines(pool, rng=r)
    return cues


def write_srt(cues: list[SubtitleCue], path: Path) -> None:
    lines: list[str] = []
    for i, c in enumerate(cues, 1):
        text = c.text.replace("\\N", "\n")
        lines.extend([str(i), f"{_fmt_srt_ts(c.start)} --> {_fmt_srt_ts(c.end)}", text, ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_ass(
    cues: list[SubtitleCue],
    path: Path,
    *,
    font_name: str = "Arial",
    font_size: int = 42,
    title_cue: tuple[float, float, str, str] | None = None,
    title_font_size: int = 72,
) -> None:
    """Legacy single-layer ASS (bottom subtitles)."""
    write_dual_layer_ass(
        path,
        lyrics_cues=cues,
        inspiration_cues=[],
        title_cue=title_cue,
        font_name=font_name,
        lyrics_font_size=font_size,
        title_font_size=title_font_size,
    )


def write_dual_layer_ass(
    path: Path,
    *,
    lyrics_cues: list[SubtitleCue],
    inspiration_cues: list[SubtitleCue],
    title_cue: tuple[float, float, str, str] | None = None,
    font_name: str = "Arial",
    lyrics_font_size: int = 42,
    inspiration_font_size: int = 64,
    title_font_size: int = 82,
    sleep_mode: bool = False,
) -> None:
    """Dual-layer ASS: OpeningTitle + InspirationCenter + LyricsBottom."""
    if sleep_mode:
        inspiration_font_size = max(48, inspiration_font_size - 12)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: OpeningTitle,{font_name},{title_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,6,2,5,60,60,0,1
Style: InspirationCenter,{font_name},{inspiration_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,4,0,5,80,80,0,1
Style: LyricsBottom,{font_name},{lyrics_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,70,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body = [header.rstrip()]
    if title_cue:
        ts, te, line_above, line_below = title_cue
        above = line_above.strip()
        below = line_below.strip()
        if below and above and below != above:
            # 鸡汤文 (smaller) above, 歌名 (large bold) below
            insp_fs = max(34, int(inspiration_font_size * 0.9))
            text = (
                f"{{\\fs{insp_fs}}}{_ass_escape(above)}"
                f"\\N{{\\fs{title_font_size}\\b1}}{_ass_escape(below)}"
            )
        else:
            text = f"{{\\fs{title_font_size}\\b1}}{_ass_escape(above or below)}"
        body.append(
            f"Dialogue: 0,{_fmt_ass_ts(ts)},{_fmt_ass_ts(te)},OpeningTitle,,0,0,0,,{text}"
        )
    for c in inspiration_cues:
        fade = "{\\fad(250,250)}"
        body.append(
            f"Dialogue: 1,{_fmt_ass_ts(c.start)},{_fmt_ass_ts(c.end)},InspirationCenter,,0,0,0,,{fade}{_ass_escape(c.text)}"
        )
    for c in lyrics_cues:
        body.append(
            f"Dialogue: 2,{_fmt_ass_ts(c.start)},{_fmt_ass_ts(c.end)},LyricsBottom,,0,0,0,,{_ass_escape(c.text)}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(body) + "\n", encoding="utf-8")
