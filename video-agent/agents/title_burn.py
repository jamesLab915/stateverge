"""Title burn-in agent — overlay configurable title for opening seconds."""

from __future__ import annotations

from pathlib import Path

from agents.common import (
    ffmpeg_bin,
    get_config,
    get_logger,
    log_error,
    render_settings,
    run_ffmpeg,
)


def title_config() -> dict:
    return get_config().get("title_burn") or {}


def is_enabled() -> bool:
    return bool(title_config().get("enabled", True))


def title_text(override: str | None = None) -> str:
    cfg = title_config()
    return (override or cfg.get("text") or "Untitled Video").strip()


def escape_drawtext(text: str) -> str:
    """Escape text for ffmpeg drawtext filter."""
    text = text.replace("\\", "\\\\")
    text = text.replace("'", "\\'")
    text = text.replace(":", "\\:")
    text = text.replace("%", "\\%")
    return text


def build_drawtext_filter(text: str | None = None) -> str:
    cfg = title_config()
    label = escape_drawtext(title_text(text))
    duration = float(cfg.get("duration") or 8)
    fontsize = int(cfg.get("fontsize") or 64)
    fontcolor = cfg.get("fontcolor") or "white"
    bordercolor = cfg.get("bordercolor") or "black"
    borderw = int(cfg.get("borderw") or 3)
    y_pos = cfg.get("y_position") or "h*0.84"
    x_expr = cfg.get("x_position") or "(w-text_w)/2"

    return (
        f"drawtext=text='{label}'"
        f":fontsize={fontsize}"
        f":fontcolor={fontcolor}"
        f":bordercolor={bordercolor}"
        f":borderw={borderw}"
        f":x={x_expr}"
        f":y={y_pos}"
        f":enable='between(t\\,0\\,{duration})'"
    )


def apply_title_burn(
    input_path: Path,
    output_path: Path,
    *,
    title: str | None = None,
) -> bool:
    """Burn title onto video for the configured opening duration."""
    log = get_logger("video-agent.title_burn")
    if not is_enabled():
        log.info("title burn disabled; copying %s → %s", input_path.name, output_path.name)
        return _copy_video(input_path, output_path)

    if output_path.resolve() == input_path.resolve():
        log.error("refusing to overwrite source: %s", input_path)
        return False

    cfg = render_settings()
    ff = ffmpeg_bin()
    vcodec = cfg.get("video_codec") or "libx264"
    preset = cfg.get("preset") or "slow"
    crf = str(cfg.get("crf") or 18)
    pix = cfg.get("pix_fmt") or "yuv420p"
    acodec = cfg.get("audio_codec") or "aac"
    abr = cfg.get("audio_bitrate") or "192k"

    vf = build_drawtext_filter(title)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ff, "-y", "-i", str(input_path),
        "-vf", vf,
        "-c:v", vcodec, "-preset", preset, "-crf", crf,
        "-pix_fmt", pix,
        "-c:a", acodec, "-b:a", abr,
        str(output_path),
    ]
    try:
        proc = run_ffmpeg(cmd, timeout=7200)
        if proc.returncode != 0:
            log.error("title burn failed: %s", (proc.stderr or "")[-800:])
            return False
        log.info("title burn: %s → %s ('%s')", input_path.name, output_path.name, title_text(title))
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception as exc:
        log_error(f"title_burn.apply_title_burn({input_path})", exc)
        return False


def _copy_video(src: Path, dst: Path) -> bool:
    ff = ffmpeg_bin()
    cfg = render_settings()
    cmd = [
        ff, "-y", "-i", str(src),
        "-c:v", cfg.get("video_codec") or "libx264",
        "-preset", cfg.get("preset") or "slow",
        "-crf", str(cfg.get("crf") or 18),
        "-pix_fmt", cfg.get("pix_fmt") or "yuv420p",
        "-c:a", cfg.get("audio_codec") or "aac",
        "-b:a", cfg.get("audio_bitrate") or "192k",
        str(dst),
    ]
    proc = run_ffmpeg(cmd, timeout=7200)
    return proc.returncode == 0 and dst.exists()
