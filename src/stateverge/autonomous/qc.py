"""QC gate — must pass before upload."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def qc_media(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    report: dict[str, Any] = {
        "path": str(path),
        "ok": False,
        "checks": {},
        "failures": [],
    }
    if not path.is_file():
        report["failures"].append("file_missing")
        return report
    size = path.stat().st_size
    report["checks"]["size_bytes"] = size
    if size < 50_000:
        report["failures"].append("file_too_small")
    try:
        r = subprocess.run(
            [
                ffprobe, "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ],
            capture_output=True, text=True, timeout=120, check=False,
        )
        data = json.loads(r.stdout or "{}")
    except Exception as exc:
        report["failures"].append(f"ffprobe_error:{exc!r}")
        return report

    fmt = data.get("format") or {}
    dur = float(fmt.get("duration") or 0)
    report["checks"]["duration_sec"] = dur
    if dur < 5:
        report["failures"].append("duration_too_short")

    has_v = False
    has_a = False
    for st in data.get("streams") or []:
        if st.get("codec_type") == "video":
            has_v = True
            w, h = int(st.get("width") or 0), int(st.get("height") or 0)
            report["checks"]["width"] = w
            report["checks"]["height"] = h
            report["checks"]["codec"] = st.get("codec_name")
            if w < 640 or h < 360:
                report["failures"].append("resolution_too_low")
        if st.get("codec_type") == "audio":
            has_a = True
    report["checks"]["has_video"] = has_v
    report["checks"]["has_audio"] = has_a
    if not has_v:
        report["failures"].append("no_video_stream")
    # audio optional for some shorts, but long should have audio
    if dur >= 900 and not has_a:
        report["failures"].append("long_form_missing_audio")

    report["ok"] = len(report["failures"]) == 0
    return report
