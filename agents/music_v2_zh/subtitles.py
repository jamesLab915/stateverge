"""Chinese MV subtitle ASS builder — title, lyrics, quotes, ending."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from agents.music_v2_zh.quotes import quotes_to_timed_cues


def _fmt_ass(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def _header(*, lyrics_fs: int, quote_fs: int, title_fs: int) -> str:
    return f"""[Script Info]
Title: StateVerge Music V2 ZH
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: OpeningTitle,PingFang SC,{title_fs},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1
Style: QuoteCenter,PingFang SC,{quote_fs},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,4,0,5,80,80,0,1
Style: LyricsBottom,PingFang SC,{lyrics_fs},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,72,1
Style: EndingCard,PingFang SC,{int(title_fs * 0.55)},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,3,1,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def lyrics_to_cues(lyrics: str, duration_sec: float) -> list[tuple[float, float, str]]:
    """Evenly distribute lyric lines across song body (catalog timing fallback)."""
    lines = []
    for raw in lyrics.splitlines():
        line = raw.strip()
        if not line or re.match(r"^\[[^\]]+\]$", line):
            continue
        lines.append(line)
    if not lines:
        return []
    start = 12.0
    end_pad = 10.0
    usable = max(30.0, duration_sec - start - end_pad)
    step = usable / len(lines)
    cues: list[tuple[float, float, str]] = []
    for i, text in enumerate(lines):
        a = start + i * step
        b = min(duration_sec - end_pad, a + max(2.8, step * 0.92))
        cues.append((a, b, text))
    return cues


def build_ass(
    *,
    title: str,
    artist: str,
    lyrics: str,
    quotes: list[str],
    duration_sec: float,
    title_seconds: float = 10.0,
    ending_seconds: float = 6.0,
    quote_min_gap: float = 20.0,
    quote_max_gap: float = 30.0,
    quote_hold: float = 5.0,
    lyrics_font_size: int = 48,
    quote_font_size: int = 44,
    title_font_size: int = 72,
) -> str:
    lines = [_header(lyrics_fs=lyrics_font_size, quote_fs=quote_font_size, title_fs=title_font_size).strip()]

    # Opening: title + author
    opening = f"{{\\fs{title_font_size}\\b1}}{_esc(title)}\\N{{\\fs{int(title_font_size * 0.55)}}}{_esc(artist)}"
    lines.append(f"Dialogue: 0,0:00:00.00,{_fmt_ass(title_seconds)},OpeningTitle,,0,0,0,,{opening}")

    # Center quotes every 20-30s
    timed = quotes_to_timed_cues(
        quotes,
        duration_sec,
        min_gap=quote_min_gap,
        max_gap=quote_max_gap,
        hold=quote_hold,
        skip_start=title_seconds + 2,
        skip_end=ending_seconds + 2,
    )
    for cue in timed:
        fade = "{\\fad(250,250)}"
        lines.append(
            f"Dialogue: 1,{_fmt_ass(cue['start'])},{_fmt_ass(cue['end'])},QuoteCenter,,0,0,0,,{fade}{_esc(cue['text'])}"
        )

    # Bottom lyrics
    for a, b, text in lyrics_to_cues(lyrics, duration_sec):
        lines.append(f"Dialogue: 2,{_fmt_ass(a)},{_fmt_ass(b)},LyricsBottom,,0,0,0,,{_esc(text)}")

    # Ending
    end_start = max(title_seconds + 5, duration_sec - ending_seconds)
    ending = "Thanks for Listening\\NStateVerge Music"
    lines.append(f"Dialogue: 0,{_fmt_ass(end_start)},{_fmt_ass(duration_sec - 0.2)},EndingCard,,0,0,0,,{_esc(ending)}")

    return "\n".join(lines) + "\n"


def write_ass(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
