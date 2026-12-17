"""Machine idle checks before heavy background jobs (MV render, ASR, etc.)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

CONTROL = Path.home() / "StateVerge_Control_Center"
SV_TRANSFER = Path("/Volumes/SV_TRANSFER")
SV_CACHE = Path("/Volumes/SV_CACHE")


def _disk_free_pct(path: Path) -> float:
    try:
        import shutil

        u = shutil.disk_usage(path)
        return 100.0 * float(u.free) / float(u.total or 1)
    except OSError:
        return 0.0


def _cpu_busy() -> bool:
    try:
        import psutil  # type: ignore

        return float(psutil.cpu_percent(interval=0.25)) >= 70.0
    except Exception:
        try:
            load1, _, _ = os.getloadavg()
            return load1 >= float(os.cpu_count() or 4) * 0.7
        except OSError:
            return False


def _proc_count(pattern: str) -> int:
    try:
        r = subprocess.run(
            ["/bin/ps", "-ax", "-o", "command="],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        n = 0
        for line in (r.stdout or "").splitlines():
            if pattern in line and "grep" not in line:
                n += 1
        return n
    except (OSError, subprocess.TimeoutExpired):
        return 0


def idle_ok(*, max_ffmpeg: int = 2, warnings: list[str] | None = None) -> bool:
    """
    True when safe to start a long MV render job.
    Blocks on: active upload, many ffmpeg, high CPU, missing volumes, low disk, safe mode.
    """
    w = warnings if warnings is not None else []
    if _proc_count("youtube_upload") > 0:
        w.append("skip_active_youtube_upload")
        return False
    if _proc_count("ffmpeg") > max_ffmpeg:
        w.append("skip_many_ffmpeg")
        return False
    if _cpu_busy():
        w.append("skip_cpu_high")
        return False
    for vol, name in ((SV_TRANSFER, "SV_TRANSFER"), (SV_CACHE, "SV_CACHE")):
        if not vol.exists():
            w.append(f"missing_volume:{name}")
            return False
        if _disk_free_pct(vol) < 10.0:
            w.append(f"skip_disk_low:{name}")
            return False
        if not os.access(vol, os.W_OK):
            w.append(f"skip_volume_not_writable:{name}")
            return False
    safe_flag = CONTROL / "logs" / "STATEVERGE_SAFE_MODE.flag"
    if safe_flag.is_file():
        w.append("skip_safe_mode_flag")
        return False
    return True


def diagnose_idle() -> dict[str, Any]:
    w: list[str] = []
    return {"idle_ok": idle_ok(warnings=w), "warnings": w}
