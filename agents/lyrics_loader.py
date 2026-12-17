"""Load sidecar lyrics (.srt / .lrc / .txt) for bottom subtitle layer."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LyricCue:
    start: float
    end: float
    text: str


LYRICS_EXTS = (".srt", ".lrc", ".txt")


def find_lyrics_sidecar(music_file: Path) -> Path | None:
    """Lyrics file next to music (same basename)."""
    music = music_file.expanduser().resolve()
    stem = music.with_suffix("")
    for ext in LYRICS_EXTS:
        candidate = stem.with_suffix(ext)
        if candidate.is_file() and not candidate.name.startswith("._"):
            return candidate
    return None


def find_lyrics_for_music(music_file: Path, *, cfg: dict | None = None) -> Path | None:
    """
    Resolve lyrics path: sidecar next to music, then lyrics library index.
    Never generates lyrics.
    """
    sidecar = find_lyrics_sidecar(music_file)
    if sidecar is not None:
        return sidecar
    if cfg is not None:
        from agents.lyrics_library import find_lyrics_in_library

        library = find_lyrics_in_library(music_file, cfg)
        if library is not None:
            return library
    return None


def lyrics_source_for_music(music_file: Path, *, cfg: dict | None = None) -> str:
    """Return sidecar | library | none."""
    if find_lyrics_sidecar(music_file) is not None:
        return "sidecar"
    if cfg is not None and find_lyrics_for_music(music_file, cfg=cfg) is not None:
        return "library"
    return "none"


def _parse_srt_ts(raw: str) -> float:
    raw = raw.strip().replace(",", ".")
    parts = raw.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(raw)


def _parse_srt(content: str) -> list[LyricCue]:
    blocks = re.split(r"\n\s*\n", content.strip(), flags=re.MULTILINE)
    cues: list[LyricCue] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        time_line = lines[1] if re.match(r"^\d+$", lines[0]) else lines[0]
        text_lines = lines[2:] if re.match(r"^\d+$", lines[0]) else lines[1:]
        m = re.match(
            r"(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})",
            time_line,
        )
        if not m:
            continue
        start = _parse_srt_ts(m.group(1))
        end = _parse_srt_ts(m.group(2))
        text = "\n".join(text_lines).strip()
        if text:
            cues.append(LyricCue(start=start, end=max(end, start + 0.5), text=text))
    return cues


def _parse_lrc_ts(raw: str) -> float:
    raw = raw.strip().strip("[]")
    if re.match(r"^\d+:\d{2}\.\d{2}$", raw):
        m, s = raw.split(":")
        return int(m) * 60 + float(s)
    if re.match(r"^\d+:\d{2}:\d{2}\.\d{2}$", raw):
        h, m, s = raw.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def _parse_lrc(content: str) -> list[LyricCue]:
    timed: list[tuple[float, str]] = []
    for line in content.splitlines():
        line = line.strip()
        if not line:
            continue
        tags = re.findall(r"\[(\d{1,2}:\d{2}(?:\.\d{2})?|\d{1,2}:\d{2}:\d{2}\.\d{2})\]", line)
        text = re.sub(r"\[[^\]]+\]", "", line).strip()
        if not text:
            continue
        for tag in tags:
            timed.append((_parse_lrc_ts(tag), text))
    timed.sort(key=lambda x: x[0])
    cues: list[LyricCue] = []
    for i, (start, text) in enumerate(timed):
        end = timed[i + 1][0] if i + 1 < len(timed) else start + 4.0
        cues.append(LyricCue(start=start, end=max(end, start + 0.8), text=text))
    return cues


def _distribute_txt_lines(lines: list[str], duration: float) -> list[LyricCue]:
    lines = [ln.strip() for ln in lines if ln.strip()]
    if not lines or duration <= 0:
        return []
    slot = duration / len(lines)
    cues: list[LyricCue] = []
    for i, text in enumerate(lines):
        start = i * slot
        end = min(duration, (i + 1) * slot)
        cues.append(LyricCue(start=start, end=max(end, start + 0.8), text=text))
    return cues


def load_lyrics_cues(
    music_file: Path,
    *,
    lyrics_path: Path | None = None,
    duration: float | None = None,
    no_lyrics: bool = False,
    cfg: dict | None = None,
    refresh_asr: bool = False,
) -> tuple[list[LyricCue], dict]:
    """Return lyric cues for bottom layer. Prefers ASR when enabled in cfg."""
    meta: dict = {
        "lyrics_enabled": False,
        "lyrics_file": None,
        "lyrics_format": None,
        "lyrics_line_count": 0,
        "lyrics_source": "none",
    }
    if no_lyrics:
        return [], meta

    if cfg and cfg.get("lyrics_asr_enabled", True):
        try:
            from agents.lyrics_asr import load_lyrics_via_asr

            cues, asr_meta = load_lyrics_via_asr(
                music_file,
                lyrics_path=lyrics_path,
                duration=duration,
                no_lyrics=False,
                cfg=cfg,
                refresh=refresh_asr,
            )
            if cues:
                return cues, asr_meta
        except Exception as exc:
            meta["lyrics_asr_error"] = str(exc)

    path = lyrics_path
    if path is None:
        path = find_lyrics_for_music(music_file, cfg=cfg)
    if path is None or not path.is_file():
        return [], meta

    meta["lyrics_source"] = lyrics_source_for_music(music_file, cfg=cfg)

    fmt = path.suffix.lower().lstrip(".")
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return [], meta

    cues: list[LyricCue] = []
    if fmt == "srt":
        cues = _parse_srt(content)
    elif fmt == "lrc":
        cues = _parse_lrc(content)
    elif fmt == "txt":
        lines = content.splitlines()
        dur = duration or 180.0
        cues = _distribute_txt_lines(lines, dur)

    meta.update({
        "lyrics_enabled": bool(cues),
        "lyrics_file": str(path),
        "lyrics_format": fmt,
        "lyrics_line_count": len(cues),
    })
    return cues, meta
