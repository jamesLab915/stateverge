"""Burn-in watermark — NYC long-channel SV v1 (transparent PNG, no black panel)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from stateverge_music.config import load_config

REF_W = 320
REF_H = 80
MARGIN_X = 40
MARGIN_Y = 40
DEFAULT_OPACITY = 0.82


def _probe_wh(path: Path) -> tuple[int, int]:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    parts = [p.strip() for p in r.stdout.strip().split(",") if p.strip()]
    if len(parts) < 2:
        raise ValueError(f"ffprobe_wh_invalid:{r.stdout!r}")
    return int(parts[-2]), int(parts[-1])


def _resolve_png(cfg: dict) -> Path:
    raw = str(cfg.get("watermark_png") or "").strip()
    if raw:
        p = Path(raw).expanduser()
        if p.is_file():
            return p
    repo = Path(str(cfg.get("stateverge_repo") or "")).expanduser()
    candidate = (
        repo
        / "assets"
        / "branding"
        / "stateverge_watermark_sv"
        / "transparent_png"
        / "sv_watermark_transparent.png"
    )
    if candidate.is_file():
        return candidate
    raise FileNotFoundError("watermark_png_missing")


def apply_watermark(video_in: Path, video_out: Path, *, log: list[str] | None = None) -> bool:
    log = log or []
    cfg = load_config()
    try:
        png = _resolve_png(cfg)
    except FileNotFoundError:
        log.append("watermark_png_missing")
        return False

    vw, vh = _probe_wh(video_in)
    opacity = float(cfg.get("watermark_opacity") or DEFAULT_OPACITY)
    pos = str(cfg.get("watermark_position") or "bottom_right").strip().lower()
    scale_mul = float(cfg.get("watermark_scale") or 1.0)

    base = max(0.35, min(1.5, float(vh) / 1080.0))
    scale = base * max(0.25, min(2.0, scale_mul))
    wm_w = max(160, int(round(REF_W * scale)))
    wm_h = max(40, int(round(REF_H * scale)))
    mx = max(20, int(round(MARGIN_X * scale)))
    my = max(20, int(round(MARGIN_Y * scale)))

    if pos == "bottom_right":
        overlay_xy = f"x=main_w-overlay_w-{mx}:y=main_h-overlay_h-{my}"
    elif pos == "top_right":
        overlay_xy = f"x=main_w-overlay_w-{mx}:y={my}"
    elif pos == "bottom_left":
        overlay_xy = f"x={mx}:y=main_h-overlay_h-{my}"
    else:
        overlay_xy = f"x={mx}:y={my}"

    op = max(0.1, min(1.0, opacity))
    filt = (
        f"[1:v]scale={wm_w}:{wm_h}:flags=lanczos,format=rgba,"
        f"colorchannelmixer=aa={op}[wm];"
        f"[0:v][wm]overlay={overlay_xy}"
    )
    log.append(f"watermark_png={png}")
    log.append(f"watermark_nyc_sv_v1 pos={pos} opacity={op} scale={scale_mul}")

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_in),
        "-i",
        str(png),
        "-filter_complex",
        filt,
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(video_out),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
    except subprocess.SubprocessError as exc:
        log.append(f"watermark_failed:{exc!r}")
        return False
    if r.returncode != 0:
        log.append(f"watermark_stderr={(r.stderr or '')[:400]}")
        return False
    return video_out.is_file()
