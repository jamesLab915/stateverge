"""ffprobe metadata extraction and orientation classification."""

from __future__ import annotations

import json
from pathlib import Path

from agents import db
from agents.common import get_config, get_logger, log_error, run_cmd, utc_now


def ffprobe_bin() -> str:
    return (get_config().get("ffmpeg") or {}).get("ffprobe_bin") or "ffprobe"


def probe_video(path: Path) -> dict | None:
    """Run ffprobe and return parsed metadata dict."""
    log = get_logger("video-agent.analyze")
    cmd = [
        ffprobe_bin(),
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    try:
        proc = run_cmd(cmd, timeout=120)
        if proc.returncode != 0:
            log.warning("ffprobe failed for %s: %s", path.name, proc.stderr)
            return None
        data = json.loads(proc.stdout or "{}")
    except Exception as exc:
        log_error(f"analyze.probe_video({path})", exc)
        return None

    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})

    duration = float(fmt.get("duration") or video.get("duration") or 0)
    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)

    fps = 0.0
    rate = video.get("r_frame_rate") or video.get("avg_frame_rate") or "0/1"
    if "/" in str(rate):
        num, den = str(rate).split("/", 1)
        try:
            fps = float(num) / float(den) if float(den) else 0.0
        except ValueError:
            fps = 0.0
    else:
        try:
            fps = float(rate)
        except ValueError:
            fps = 0.0

    tags = fmt.get("tags") or video.get("tags") or {}
    creation_time = tags.get("creation_time") or tags.get("DATE") or tags.get("date")

    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": round(fps, 3),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "creation_time": creation_time,
        "orientation": classify_orientation(width, height),
    }


def classify_orientation(width: int, height: int) -> str:
    """Return 'landscape', 'portrait', or 'square'."""
    cfg = get_config()
    min_ratio = float((cfg.get("clip_selector") or {}).get("landscape_min_ratio") or 1.2)
    if width <= 0 or height <= 0:
        return "unknown"
    ratio = width / height
    if ratio >= min_ratio:
        return "landscape"
    if ratio <= (1.0 / min_ratio):
        return "portrait"
    return "square"


def analyze_file(path: Path) -> dict | None:
    log = get_logger("video-agent.analyze")
    meta = probe_video(path)
    if not meta:
        db.update_media(str(path), status="failed", error_message="ffprobe failed")
        return None
    try:
        db.update_media(
            str(path),
            duration=meta["duration"],
            width=meta["width"],
            height=meta["height"],
            fps=meta["fps"],
            video_codec=meta["video_codec"],
            audio_codec=meta["audio_codec"],
            creation_time=meta["creation_time"],
            orientation=meta["orientation"],
            status="probed",
            analyzed_at=utc_now(),
            error_message=None,
        )
        log.info(
            "probed %s: %dx%d %.1fs %s",
            path.name,
            meta["width"],
            meta["height"],
            meta["duration"],
            meta["orientation"],
        )
        return meta
    except Exception as exc:
        log_error(f"analyze.analyze_file({path})", exc)
        db.update_media(str(path), status="failed", error_message=str(exc))
        return None


def analyze_all() -> int:
    """Probe all pending / probed media in the index."""
    log = get_logger("video-agent.analyze")
    rows = db.list_media()
    count = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            log.warning("missing file: %s", path)
            db.update_media(str(path), status="missing")
            continue
        if row.get("duration") and row.get("status") == "analyzed":
            continue
        if analyze_file(path):
            count += 1
    log.info("probed %d file(s)", count)
    return count
