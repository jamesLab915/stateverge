"""Title cover burn + thumbnail export."""
from __future__ import annotations

import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agents.music_titles import slugify

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def title_display_lines(song_title: str, cfg: dict[str, Any], *, rng: random.Random | None = None) -> tuple[str, str]:
    channel = str(cfg.get("channel_name") or "StateVerge Light")
    tagline = str(cfg.get("tagline") or "Music for Quiet Minds")
    r = rng or random.Random()
    sub_options = [
        tagline,
        channel,
        "Your story is not finished.",
        "Music for Quiet Minds",
    ]
    return song_title, r.choice(sub_options)


def title_cue_tuple(
    song_title: str,
    cfg: dict[str, Any],
    *,
    rng: random.Random | None = None,
    thumbnail_subtitle: str | None = None,
    opening_inspiration: str | None = None,
    subtitle: str | None = None,
) -> tuple[float, float, str, str]:
    """
    Opening title cue: (start, end, line_above, line_below).
    When opening_inspiration is set: 鸡汤文 above, 歌名 below (both centered).
    When subtitle is set (no inspiration): info line above, song title below.
    """
    dur = float(cfg.get("title_burn_duration_sec") or 10)
    dur = max(3.0, min(20.0, dur))
    _ = rng, thumbnail_subtitle
    song = song_title.strip()
    insp = (opening_inspiration or "").strip().replace("\n", "\\N")
    info = (subtitle or cfg.get("title_burn_subtitle") or "").strip()
    if cfg.get("opening_inspiration_above_title", True) and insp:
        return (0.0, dur, insp, song)
    if info and info != song:
        return (0.0, dur, info, song)
    return (0.0, dur, song, "")


def build_drawtext_chain(song_title: str, cfg: dict[str, Any], *, rng: random.Random | None = None) -> str:
    """Fallback ffmpeg drawtext chain (no ASS): centered large song title."""
    _ = rng
    dur = float(cfg.get("title_burn_duration_sec") or 10)
    fs = int(cfg.get("title_font_size") or 96)
    main_esc = song_title.strip().replace("'", "\\'").replace(":", "\\:")
    fade = f"between(t\\,0\\,{dur})"
    return (
        f"drawtext=text='{main_esc}':fontsize={fs}:fontcolor=white:borderw=4:bordercolor=black"
        f":x=(w-text_w)/2:y=(h-text_h)/2:enable='{fade}'"
    )


def _escape_drawtext(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:").replace("%", "\\%")


def thumbnail_font_size(cfg: dict[str, Any]) -> int:
    """Large centered song title on 1280×720 cover."""
    if cfg.get("thumbnail_font_size"):
        return int(cfg["thumbnail_font_size"])
    title_fs = int(cfg.get("title_font_size") or 96)
    return max(56, int(title_fs * 720 / 1080))


def export_thumbnail(
    *,
    video_path: Path | None = None,
    material_path: Path | None = None,
    title: str,
    cfg: dict[str, Any],
    output_path: Path | None = None,
    rng: random.Random | None = None,
    subtitle: str | None = None,
) -> Path:
    """Export 1280x720 JPG thumbnail with centered song title overlay."""
    _ = rng
    song = title.strip()
    sub = (subtitle or str(cfg.get("title_burn_subtitle") or "")).strip()
    fs = thumbnail_font_size(cfg)
    sub_fs = max(28, int(fs * float(cfg.get("title_info_font_scale") or 0.55)))
    thumb_dir = Path(str(cfg.get("thumbnail_output_dir") or Path(str(cfg["output_dir"])) / "thumbnails"))
    thumb_dir.mkdir(parents=True, exist_ok=True)
    out = output_path or (thumb_dir / f"{slugify(title)}.jpg")

    src = video_path or material_path
    if src is None:
        raise RuntimeError("video_path or material_path required for thumbnail")
    src = src.expanduser().resolve()
    if not src.is_file():
        raise RuntimeError(f"thumbnail source missing: {src}")

    main_esc = _escape_drawtext(song)
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,"
        "crop=1280:720,"
        f"drawtext=text='{main_esc}':fontsize={fs}:fontcolor=white:borderw=4:bordercolor=black"
        f":x=(w-text_w)/2:y=(h-text_h)/2+{sub_fs // 2 if sub else 0}"
    )
    if sub:
        sub_esc = _escape_drawtext(sub[:80])
        vf += (
            f",drawtext=text='{sub_esc}':fontsize={sub_fs}:fontcolor=white:borderw=3:bordercolor=black"
            f":x=(w-text_w)/2:y=(h-text_h)/2-{fs // 2}"
        )
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "0.5", "-i", str(src),
        "-frames:v", "1",
        "-vf", vf,
        "-q:v", "2",
        str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "thumbnail export failed")[-800:])
    return out
