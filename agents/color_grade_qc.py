"""Post-grade QC — scopes-inspired validation without modifying sources."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"


@dataclass
class QcResult:
    ok: bool
    path: Path
    checks: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "path": str(self.path),
            "checks": self.checks,
            "errors": self.errors,
            "warnings": self.warnings,
            "scores": self.scores,
        }


def _probe(path: Path) -> dict[str, Any]:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        return json.loads(r.stdout or "{}") if r.returncode == 0 else {}
    except (OSError, json.JSONDecodeError, subprocess.TimeoutExpired):
        return {}


def _signalstats_at(path: Path, time_sec: float = 1.0) -> dict[str, float]:
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{time_sec:.2f}",
        "-i",
        str(path),
        "-frames:v",
        "1",
        "-vf",
        "signalstats,metadata=print:file=-",
        "-f",
        "null",
        "-",
    ]
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, check=False
        )
        text = (r.stderr or "") + (r.stdout or "")
    except (OSError, subprocess.TimeoutExpired):
        return {}

    keys = {
        "y_avg": "lavfi.signalstats.YAVG",
        "y_min": "lavfi.signalstats.YMIN",
        "y_max": "lavfi.signalstats.YMAX",
        "u_avg": "lavfi.signalstats.UAVG",
        "v_avg": "lavfi.signalstats.VAVG",
    }
    out: dict[str, float] = {}
    for name, key in keys.items():
        for line in text.splitlines():
            if key in line and "=" in line:
                try:
                    val = float(line.split("=", 1)[1].strip())
                    out[name] = val / 255.0 if name.startswith("y_") or name.endswith("_avg") else val
                except ValueError:
                    pass
                break
    return out


def validate_graded_output(
    output_path: Path,
    *,
    source_analysis: dict[str, Any] | None = None,
    qc_cfg: dict[str, Any] | None = None,
) -> QcResult:
    cfg = qc_cfg or {}
    result = QcResult(ok=False, path=output_path)

    if not output_path.is_file():
        result.errors.append("output_missing")
        return result

    probe = _probe(output_path)
    fmt = probe.get("format") or {}
    v = next((s for s in (probe.get("streams") or []) if s.get("codec_type") == "video"), {})
    duration = float(fmt.get("duration") or 0)
    width = int(v.get("width") or 0)
    height = int(v.get("height") or 0)

    result.checks["duration_sec"] = duration
    result.checks["width"] = width
    result.checks["height"] = height
    result.checks["codec"] = v.get("codec_name")
    result.checks["bytes"] = output_path.stat().st_size

    min_w = int(cfg.get("min_width") or 1920)
    min_h = int(cfg.get("min_height") or 1080)
    if width < min_w or height < min_h:
        result.errors.append("resolution_below_minimum")
    if duration <= 0.5:
        result.errors.append("duration_too_short")

    stats = _signalstats_at(output_path, min(2.0, max(0.5, duration * 0.1)))
    result.checks["signalstats"] = stats

    y_min = stats.get("y_min", 0.0)
    y_max = stats.get("y_max", 1.0)
    max_black = float(cfg.get("max_black_level") or 0.08)
    min_headroom = float(cfg.get("min_highlight_headroom") or 0.02)

    if y_min > max_black:
        result.warnings.append("black_level_high_crushed_shadows")
    if y_max > 1.0 - min_headroom:
        result.warnings.append("highlights_near_clip")

    clarity = min(1.0, max(0.0, (stats.get("y_avg", 0.45) - 0.25) / 0.35))
    cleanliness = min(1.0, max(0.0, 1.0 - max(0.0, y_min - 0.02) * 8))
    result.scores["clarity_proxy"] = round(clarity, 3)
    result.scores["black_cleanliness"] = round(cleanliness, 3)

    src = source_analysis or {}
    if src.get("noise_level") == "high" and cleanliness < 0.55:
        result.warnings.append("noise_still_visible_in_shadows")

    result.ok = not result.errors
    return result
