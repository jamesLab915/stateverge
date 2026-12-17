"""ffprobe quality gate for rendered music videos."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

FFPROBE = shutil.which("ffprobe") or "ffprobe"


def _probe_json(path: Path) -> dict[str, Any]:
    r = subprocess.run(
        [
            FFPROBE,
            "-v", "error",
            "-show_format",
            "-show_streams",
            "-of", "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "ffprobe failed")[-800:])
    return json.loads(r.stdout or "{}")


def verify_render(
    output_path: Path,
    *,
    target_duration_sec: float,
    min_duration_ratio: float = 0.95,
    expected_width: int = 1920,
    expected_height: int = 1080,
) -> dict[str, Any]:
    path = output_path.expanduser().resolve()
    errors: list[str] = []
    if not path.is_file():
        return {"ok": False, "errors": ["video file missing"], "path": str(path)}

    try:
        data = _probe_json(path)
    except Exception as exc:
        return {"ok": False, "errors": [str(exc)], "path": str(path)}

    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    duration = float(fmt.get("duration") or 0.0)
    min_dur = target_duration_sec * min_duration_ratio
    if duration < min_dur:
        errors.append(f"duration {duration:.1f}s < target {min_dur:.1f}s ({min_duration_ratio:.0%})")

    vstreams = [s for s in streams if s.get("codec_type") == "video"]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]
    if not vstreams:
        errors.append("no video stream")
    if not astreams:
        errors.append("no audio stream")

    v = vstreams[0] if vstreams else {}
    w = int(v.get("width") or 0)
    h = int(v.get("height") or 0)
    if w <= 0 or h <= 0:
        errors.append("invalid resolution")
    else:
        ratio = w / h
        if abs(ratio - (16 / 9)) > 0.08:
            errors.append(f"not 16:9 ({w}x{h})")
        if w < expected_width * 0.9 or h < expected_height * 0.9:
            errors.append(f"resolution below 1080p ({w}x{h})")

    vcodec = str(v.get("codec_name") or "").lower()
    acodec = str((astreams[0] or {}).get("codec_name") or "").lower()
    if vcodec and vcodec not in ("h264", "avc1"):
        errors.append(f"video codec not h264 ({vcodec})")
    if acodec and acodec not in ("aac", "mp4a"):
        errors.append(f"audio codec not aac ({acodec})")

    return {
        "ok": not errors,
        "errors": errors,
        "path": str(path),
        "duration": round(duration, 3),
        "width": w,
        "height": h,
        "video_codec": vcodec,
        "audio_codec": acodec,
        "target_duration_sec": round(target_duration_sec, 3),
    }
