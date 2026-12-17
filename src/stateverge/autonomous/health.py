"""Health / resource awareness for the autonomous orchestrator."""

from __future__ import annotations

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from utils.storage_roots import get_output_root, get_storage_root, get_work_root
except Exception:  # pragma: no cover
    def get_storage_root():  # type: ignore
        return Path("/Volumes/Stateverge")

    def get_work_root():  # type: ignore
        return Path("/Volumes/SV_CACHE")

    def get_output_root():  # type: ignore
        return Path("/Volumes/SV_TRANSFER")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _disk(path: Path) -> dict[str, Any]:
    try:
        u = shutil.disk_usage(str(path if path.exists() else path.anchor or "/"))
        return {
            "path": str(path),
            "online": path.exists(),
            "total_gb": round(u.total / (1024**3), 1),
            "free_gb": round(u.free / (1024**3), 1),
            "used_pct": round(100.0 * u.used / max(u.total, 1), 1),
        }
    except OSError as exc:
        return {"path": str(path), "online": False, "error": repr(exc)}


def collect_health(cfg: dict[str, Any], *, root: Path) -> dict[str, Any]:
    volumes = [
        get_storage_root(),
        get_work_root(),
        get_output_root(),
        Path("/Volumes/SV_BACKUP"),
        Path("/Volumes/SV_CACHE"),
        Path("/Volumes/SV_TRANSFER"),
    ]
    inbox_online = []
    for d in cfg.get("inbox_dirs") or []:
        p = Path(d)
        inbox_online.append({"path": str(p), "online": p.is_dir()})

    yt_token = root / "secrets" / "youtube_token_nyc.json"
    if not yt_token.is_file():
        # common alternate locations
        for cand in (
            root / "data" / "youtube" / "token_nyc.json",
            Path.home() / ".config" / "stateverge" / "youtube_token_nyc.json",
        ):
            if cand.is_file():
                yt_token = cand
                break

    load_avg = None
    try:
        load_avg = list(os.getloadavg())
    except (OSError, AttributeError):
        pass

    attention: list[str] = []
    for v in volumes:
        if "Stateverge" in str(v) or "SV_CACHE" in str(v) or "SV_BACKUP" in str(v):
            if not v.exists():
                attention.append(f"volume_offline:{v}")
    if not any(x["online"] for x in inbox_online):
        attention.append("no_inbox_online")

    status = "ONLINE"
    if attention:
        status = "DEGRADED"
    if not (root / "data" / "autonomous").exists():
        status = "STOPPED"

    return {
        "ts": _utc(),
        "system": status,
        "load_avg": load_avg,
        "volumes": [_disk(v) for v in volumes],
        "inbox": inbox_online,
        "youtube_token_present": yt_token.is_file(),
        "youtube_token_path": str(yt_token) if yt_token.is_file() else None,
        "davinci_script": (root / "scripts" / "davinci_studio" / "run_davinci_folder_job.py").is_file(),
        "attention": attention,
        "render_env": os.environ.get("SV_AUTONOMOUS_RENDER") == "1",
        "upload_env": os.environ.get("SV_AUTONOMOUS_UPLOAD") == "1",
    }
