"""Lightweight immutable media probe (ffprobe only)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

RAIN_RE = re.compile(r"(rain|rainy|wet|storm)", re.I)
NIGHT_RE = re.compile(r"(night|midnight|晚|夜)", re.I)
FERRY_RE = re.compile(r"(ferry|staten)", re.I)


def asset_id_for(path: Path) -> str:
    """Stable ID: hash of the identity (pre-NAS) path so metadata keeps matching."""
    ident = path
    try:
        from utils.storage_roots import identity_path

        ident = identity_path(path)
    except Exception:
        ident = path
    try:
        key = str(ident.resolve())
    except OSError:
        key = str(ident)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def probe(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    out: dict[str, Any] = {
        "path": str(path),
        "probe_ok": False,
        "duration_sec": 0.0,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "codec": "",
        "size_bytes": 0,
    }
    try:
        out["size_bytes"] = int(path.stat().st_size)
    except OSError:
        return out
    try:
        r = subprocess.run(
            [
                ffprobe, "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ],
            capture_output=True, text=True, timeout=90, check=False,
        )
        data = json.loads(r.stdout or "{}")
        fmt = data.get("format") or {}
        out["duration_sec"] = float(fmt.get("duration") or 0)
        for st in data.get("streams") or []:
            if st.get("codec_type") == "video":
                out["width"] = int(st.get("width") or 0)
                out["height"] = int(st.get("height") or 0)
                out["codec"] = str(st.get("codec_name") or "")
                fr = str(st.get("r_frame_rate") or "0/1")
                if "/" in fr:
                    a, b = fr.split("/", 1)
                    try:
                        out["fps"] = float(a) / max(float(b), 1e-6)
                    except ValueError:
                        pass
                break
        out["probe_ok"] = out["duration_sec"] > 0
    except Exception as exc:
        out["error"] = repr(exc)
    name = path.name.lower()
    out["hints"] = {
        "rain": bool(RAIN_RE.search(name)),
        "night": bool(NIGHT_RE.search(name)),
        "ferry": bool(FERRY_RE.search(name) or "ferry" in str(path).lower()),
    }
    return out


def classify_content(probe_row: dict[str, Any], path: Path) -> str:
    hints = probe_row.get("hints") or {}
    if hints.get("ferry"):
        return "ferry"
    if hints.get("rain") and hints.get("night"):
        return "rain_night_drive"
    if hints.get("rain"):
        return "rain_drive"
    if hints.get("night"):
        return "night_manhattan"
    blob = str(path).lower()
    if "airport" in blob or "jfk" in blob or "lga" in blob:
        return "airport_drive"
    if any(k in blob for k in ("fdr", "bqe", "highway", "expressway")):
        return "highway_drive"
    return "manhattan_drive"
