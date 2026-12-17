"""Burn-in watermark — same filter chain as NYC ``apply_stateverge_ambient_watermark.py``."""
from __future__ import annotations

import subprocess
from pathlib import Path

from stateverge_music.config import load_config

REF_W = 320
REF_H = 80
MARGIN_X = 40
MARGIN_Y = 40
DEFAULT_OPACITY = 0.82
DEFAULT_PNG = (
    Path(__file__).resolve().parents[2]
    / "assets"
    / "branding"
    / "stateverge_watermark_sv"
    / "transparent_png"
    / "sv_watermark_transparent.png"
)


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


def resolve_watermark_png(cfg: dict | None = None) -> Path:
    cfg = cfg or load_config()
    raw = str(cfg.get("watermark_png") or "").strip()
    if raw:
        p = Path(raw).expanduser()
        if p.is_file():
            return p
    repo = Path(str(cfg.get("stateverge_repo") or "")).expanduser()
    candidate = repo / "assets" / "branding" / "stateverge_watermark_sv" / "transparent_png" / "sv_watermark_transparent.png"
    if candidate.is_file():
        return candidate
    if DEFAULT_PNG.is_file():
        return DEFAULT_PNG
    raise FileNotFoundError("watermark_png_missing")


def overlay_filter(*, video_w: int, video_h: int, opacity: float, position: str, scale_mul: float = 1.0) -> str:
    """NYC long-channel scale + 40px safe margin; optional scale_mul from config."""
    base = max(0.35, min(1.5, float(video_h) / 1080.0))
    scale = base * max(0.25, min(2.0, float(scale_mul or 1.0)))
    wm_w = max(160, int(round(REF_W * scale)))
    wm_h = max(40, int(round(REF_H * scale)))
    mx = max(20, int(round(MARGIN_X * scale)))
    my = max(20, int(round(MARGIN_Y * scale)))
    pos = (position or "bottom_right").strip().lower()
    if pos == "bottom_right":
        overlay_xy = f"x=main_w-overlay_w-{mx}:y=main_h-overlay_h-{my}"
    elif pos == "top_right":
        overlay_xy = f"x=main_w-overlay_w-{mx}:y={my}"
    elif pos == "bottom_left":
        overlay_xy = f"x={mx}:y=main_h-overlay_h-{my}"
    else:
        overlay_xy = f"x={mx}:y={my}"
    op = max(0.1, min(1.0, float(opacity)))
    return (
        f"[1:v]scale={wm_w}:{wm_h}:flags=lanczos,format=rgba,"
        f"colorchannelmixer=aa={op}[wm];"
        f"[0:v][wm]overlay={overlay_xy}"
    )


def apply_watermark(video_in: Path, video_out: Path, *, log: list[str] | None = None) -> bool:
    log = log or []
    cfg = load_config()
    try:
        png = resolve_watermark_png(cfg)
    except FileNotFoundError:
        log.append("watermark_png_missing")
        return False

    vw, vh = _probe_wh(video_in)
    opacity = float(cfg.get("watermark_opacity") or DEFAULT_OPACITY)
    pos = str(cfg.get("watermark_position") or "bottom_right")
    scale_mul = float(cfg.get("watermark_scale") or 1.0)
    filt = overlay_filter(video_w=vw, video_h=vh, opacity=opacity, position=pos, scale_mul=scale_mul)
    log.append(f"watermark_png={png}")
    log.append(f"watermark_filter=nyc_sv_v1 pos={pos} opacity={opacity} scale={scale_mul}")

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
