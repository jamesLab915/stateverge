"""Scene analysis for color grade agent — probe, histogram, scene class."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"


@dataclass
class FrameStats:
    time_sec: float
    y_avg: float
    y_min: float
    y_max: float
    u_avg: float
    v_avg: float


@dataclass
class SceneAnalysis:
    input_path: Path
    duration_sec: float
    width: int
    height: int
    codec: str | None
    capture_hour: int | None
    scene_class: str
    exposure_bias: str
    noise_level: str
    recommended_preset: str
    preset_overrides: dict[str, Any] = field(default_factory=dict)
    frame_stats: list[FrameStats] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input": str(self.input_path),
            "duration_sec": self.duration_sec,
            "width": self.width,
            "height": self.height,
            "codec": self.codec,
            "capture_hour": self.capture_hour,
            "scene_class": self.scene_class,
            "exposure_bias": self.exposure_bias,
            "noise_level": self.noise_level,
            "recommended_preset": self.recommended_preset,
            "preset_overrides": self.preset_overrides,
            "frame_stats": [s.__dict__ for s in self.frame_stats],
            "warnings": self.warnings,
            "meta": self.meta,
        }


def _probe_video(path: Path) -> dict[str, Any]:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if r.returncode != 0:
            return {}
        return json.loads(r.stdout or "{}")
    except (OSError, json.JSONDecodeError, subprocess.TimeoutExpired):
        return {}


def _capture_hour_from_name(path: Path) -> int | None:
    # StateVerge iPhone naming: 2026_06_14_18_41_07_IMG_3158.MOV
    m = re.search(r"(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})", path.stem)
    if m:
        return int(m.group(4))
    m2 = re.search(r"T(\d{2})", path.stem)
    if m2:
        return int(m2.group(1))
    return None


def _sample_frame_stats(path: Path, duration: float, *, samples: int = 4, norm: float = 255.0) -> list[FrameStats]:
    """Lightweight luma/chroma stats via ffmpeg signalstats on sparse frames."""
    if duration <= 0:
        return []
    times = [duration * i / max(1, samples) for i in range(samples)]
    out: list[FrameStats] = []
    for t in times:
        cmd = [
            FFMPEG,
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{t:.3f}",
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
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)
            text = (r.stderr or "") + (r.stdout or "")
            y_avg = _parse_meta(text, "lavfi.signalstats.YAVG", default=128.0) / norm
            y_min = _parse_meta(text, "lavfi.signalstats.YMIN", default=0.0) / norm
            y_max = _parse_meta(text, "lavfi.signalstats.YMAX", default=255.0) / norm
            u_avg = _parse_meta(text, "lavfi.signalstats.UAVG", default=128.0) / norm
            v_avg = _parse_meta(text, "lavfi.signalstats.VAVG", default=128.0) / norm
            out.append(FrameStats(time_sec=t, y_avg=y_avg, y_min=y_min, y_max=y_max, u_avg=u_avg, v_avg=v_avg))
        except (OSError, subprocess.TimeoutExpired):
            continue
    return out


def _parse_meta(text: str, key: str, *, default: float) -> float:
    for line in text.splitlines():
        if key in line:
            parts = line.split("=")
            if len(parts) >= 2:
                try:
                    return float(parts[-1].strip())
                except ValueError:
                    pass
    return default


def _classify_scene(
    path: Path,
    hour: int | None,
    stats: list[FrameStats],
    rules: dict[str, Any],
) -> tuple[str, str, str]:
    """Return (scene_class, exposure_bias, noise_level)."""
    name = path.stem.lower()
    y_avg = sum(s.y_avg for s in stats) / len(stats) if stats else 0.45
    y_min = min((s.y_min for s in stats), default=0.0)
    y_max = max((s.y_max for s in stats), default=1.0)

    night_kw = [str(k).lower() for k in (rules.get("night_keywords") or [])]
    night_thresh = int(rules.get("night_hour_threshold") or 20)
    sunset_range = rules.get("sunset_hour_range") or [17, 20]

    is_night = (hour is not None and hour >= night_thresh) or any(k in name for k in night_kw)
    is_sunset = (
        hour is not None and sunset_range[0] <= hour <= sunset_range[1]
    ) or any(k in name for k in ("sunset", "golden", "dusk", "18_", "19_"))

    if is_night or y_avg < 0.28:
        scene = "night_skyline"
    elif is_sunset or (0.28 <= y_avg <= 0.55 and y_max < 0.92):
        scene = "sunset_blue_hour"
    elif y_avg > 0.55:
        scene = "day_bright"
    else:
        scene = "mixed"

    if y_avg < 0.25:
        exposure = "under"
    elif y_avg > 0.58:
        exposure = "over"
    else:
        exposure = "balanced"

    shadow_depth = max(0.0, 0.35 - y_min)
    noise = "high" if shadow_depth > 0.12 or (is_night and y_min < 0.06) else "medium" if shadow_depth > 0.06 else "low"
    return scene, exposure, noise


def _recommend_preset(scene: str, exposure: str, noise: str) -> str:
    if scene == "night_skyline":
        return "skyline_night"
    if scene in ("sunset_blue_hour", "mixed"):
        return "skyline_sunset" if noise != "high" else "skyline_clear_punchy"
    if scene == "day_bright":
        return "natural_rec709"
    return "skyline_clear_punchy"


def _build_overrides(scene: str, exposure: str, noise: str) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    denoise = {"strength": 0.48, "chroma_boost": 1.7, "temporal": 0.32, "atadenoise": True}

    if noise == "high":
        denoise["strength"] = 0.58
        denoise["temporal"] = 0.42
        denoise["chroma_boost"] = 1.85
        if scene != "night_skyline":
            overrides.setdefault("creative", {})["cas_strength"] = 0.32
            overrides.setdefault("creative", {})["midtone_detail"] = 18
    elif noise == "low":
        denoise["strength"] = 0.38
        denoise["temporal"] = 0.22

    if exposure == "under" and scene != "night_skyline":
        overrides.setdefault("creative", {})["clarity_lift"] = 0.06
    if exposure == "over":
        overrides.setdefault("creative", {})["highlights_pct"] = -14

    if scene == "night_skyline":
        denoise["strength"] = max(denoise["strength"], 0.64)
        denoise["chroma_boost"] = max(denoise.get("chroma_boost", 1.7), 2.1)
        denoise["luma_mult"] = 0.55
        creative = overrides.setdefault("creative", {})
        creative["cas_strength"] = 0
        creative["midtone_detail"] = 0
        creative["clarity_lift"] = 0
        creative["shadows_pct"] = 10 if exposure == "under" else 7
        creative["green_shift"] = -0.03
        if exposure == "over":
            creative["highlights_pct"] = -16
            creative["black_point"] = 0.004

    overrides["denoise"] = denoise
    return overrides


def analyze_scene(path: Path, *, agent_cfg: dict[str, Any] | None = None) -> SceneAnalysis:
    cfg = agent_cfg or {}
    rules = cfg.get("scene_rules") or {}
    probe = _probe_video(path)
    fmt = probe.get("format") or {}
    vstream = next((s for s in (probe.get("streams") or []) if s.get("codec_type") == "video"), {})
    duration = float(fmt.get("duration") or 0)
    width = int(vstream.get("width") or 0)
    height = int(vstream.get("height") or 0)
    codec = vstream.get("codec_name")
    pix_fmt = str(vstream.get("pix_fmt") or "")
    norm = 1023.0 if "10" in pix_fmt else (4095.0 if "12" in pix_fmt else 255.0)

    hour = _capture_hour_from_name(path)
    stats = _sample_frame_stats(path, duration, norm=norm)
    scene, exposure, noise = _classify_scene(path, hour, stats, rules)
    preset = _recommend_preset(scene, exposure, noise)
    overrides = _build_overrides(scene, exposure, noise)

    warnings: list[str] = []
    if width < 1920:
        warnings.append("low_resolution_source")
    if not stats:
        warnings.append("frame_stats_unavailable")

    return SceneAnalysis(
        input_path=path.resolve(),
        duration_sec=duration,
        width=width,
        height=height,
        codec=codec,
        capture_hour=hour,
        scene_class=scene,
        exposure_bias=exposure,
        noise_level=noise,
        recommended_preset=preset,
        preset_overrides=overrides,
        frame_stats=stats,
        warnings=warnings,
        meta={
            "analyzed_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "pix_fmt": pix_fmt,
            "stats_norm": norm,
        },
    )
