"""Score video footage for StateVerge Light mood matching."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCORE_PRESETS: dict[str, int] = {
    "hoboken_night": 100,
    "manhattan_sunset": 95,
    "skyline_night": 95,
    "ferry_ocean": 90,
    "ocean_sunset": 90,
    "governors_island": 85,
    "brooklyn_bridge": 80,
    "waterfront": 75,
    "generic_driving": 60,
    "unknown": 40,
}

TAG_KEYWORDS: dict[str, list[str]] = {
    "hoboken": ["hoboken"],
    "manhattan": ["manhattan", "midtown", "times_square", "times-square"],
    "skyline": ["skyline", "cityscape", "city_lights", "city-lights"],
    "ferry": ["ferry", "staten", "hudson_crossing"],
    "ocean": ["ocean", "pacific", "atlantic", "beach", "shore", "wave"],
    "sunset": ["sunset", "golden_hour", "golden-hour", "dusk"],
    "sunrise": ["sunrise", "dawn", "morning", "daybreak"],
    "night": ["night", "midnight", "evening", "afterdark", "after_dark"],
    "brooklyn_bridge": ["brooklyn_bridge", "brooklyn-bridge", "bb_bridge"],
    "governors_island": ["governors_island", "governors-island", "gov_island"],
    "waterfront": ["waterfront", "pier", "dock", "harbor", "harbour", "boardwalk"],
    "hawaii": ["hawaii", "honolulu", "maui", "oahu", "kauai"],
    "driving": ["driving", "drive", "highway", "fdr", "west_side", "westside"],
    "city": ["city", "urban", "street", "avenue", "nyc"],
    "window": ["window", "rain", "rainy", "indoor"],
    "slow": ["slow", "calm", "quiet", "still", "peaceful"],
    "city_lights": ["city_lights", "city-lights", "neon", "lights"],
}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm_key(path: Path) -> str:
    return str(path.expanduser().resolve())


def scores_cache_path(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg["cache_dir"])) / "material_scores.json"


def _tokenize(path: Path) -> str:
    text = f"{path.parent.name}/{path.name}".lower()
    text = re.sub(r"[^\w]+", "_", text)
    return text


def _detect_tags(path: Path) -> list[str]:
    blob = _tokenize(path)
    tags: list[str] = []
    for tag, keywords in TAG_KEYWORDS.items():
        if any(kw in blob for kw in keywords):
            tags.append(tag)
    return tags or ["unknown"]


def _classify_preset(tags: list[str], duration: float) -> tuple[str, int]:
    tagset = set(tags)
    if "hoboken" in tagset and "night" in tagset:
        return "hoboken_night", SCORE_PRESETS["hoboken_night"]
    if "manhattan" in tagset and "sunset" in tagset:
        return "manhattan_sunset", SCORE_PRESETS["manhattan_sunset"]
    if "skyline" in tagset and "night" in tagset:
        return "skyline_night", SCORE_PRESETS["skyline_night"]
    if "ferry" in tagset and ("ocean" in tagset or "waterfront" in tagset):
        return "ferry_ocean", SCORE_PRESETS["ferry_ocean"]
    if "ocean" in tagset and "sunset" in tagset:
        return "ocean_sunset", SCORE_PRESETS["ocean_sunset"]
    if "governors_island" in tagset:
        return "governors_island", SCORE_PRESETS["governors_island"]
    if "brooklyn_bridge" in tagset:
        return "brooklyn_bridge", SCORE_PRESETS["brooklyn_bridge"]
    if "waterfront" in tagset or "hawaii" in tagset:
        return "waterfront", SCORE_PRESETS["waterfront"]
    if "driving" in tagset:
        return "generic_driving", SCORE_PRESETS["generic_driving"]
    if duration >= 20.0 and ("skyline" in tagset or "manhattan" in tagset):
        return "skyline_night", SCORE_PRESETS["skyline_night"] - 5
    return "unknown", SCORE_PRESETS["unknown"]


def score_one_material(path: Path, *, duration: float | None = None) -> dict[str, Any]:
    from agents.music_video_renderer import probe_duration

    p = path.expanduser().resolve()
    dur = duration if duration is not None else probe_duration(p)
    tags = _detect_tags(p)
    preset, base = _classify_preset(tags, dur)
    bonus = 0
    if dur >= 30.0:
        bonus += 3
    if dur >= 60.0:
        bonus += 2
    if "unknown" not in tags:
        bonus += min(5, len(tags))
    score = min(100, base + bonus)
    return {
        "path": _norm_key(p),
        "score": score,
        "tags": tags,
        "preset": preset,
        "duration": round(float(dur), 3),
        "filename": p.name,
    }


def load_scores_cache(cfg: dict[str, Any]) -> dict[str, Any]:
    path = scores_cache_path(cfg)
    if not path.is_file():
        return {"version": 1, "updated_at": None, "materials": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"version": 1, "updated_at": None, "materials": []}
    if not isinstance(data.get("materials"), list):
        data["materials"] = []
    return data


def save_scores_cache(data: dict[str, Any], cfg: dict[str, Any]) -> Path:
    path = scores_cache_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def score_materials(cfg: dict[str, Any], *, refresh: bool = True) -> dict[str, Any]:
    from agents.music_video_renderer import scan_videos

    videos = scan_videos(cfg.get("video_sources") or [], root_only=cfg.get("video_sources_root_only") or [])
    cached = load_scores_cache(cfg)
    by_path = {m["path"]: m for m in cached.get("materials") or [] if m.get("path")}

    scored: list[dict[str, Any]] = []
    for v in videos:
        key = _norm_key(v)
        if not refresh and key in by_path:
            scored.append(by_path[key])
            continue
        try:
            scored.append(score_one_material(v))
        except Exception as exc:
            scored.append({
                "path": key,
                "score": SCORE_PRESETS["unknown"],
                "tags": ["unknown"],
                "preset": "unknown",
                "duration": 0.0,
                "filename": v.name,
                "error": str(exc),
            })

    scored.sort(key=lambda x: (-int(x.get("score") or 0), -float(x.get("duration") or 0)))
    payload = {"version": 1, "materials": scored}
    save_scores_cache(payload, cfg)
    return {
        "status": "ok",
        "cache_file": str(scores_cache_path(cfg)),
        "material_count": len(scored),
        "top_scores": scored[:5],
        "score_distribution": _score_distribution(scored),
    }


def _score_distribution(scored: list[dict[str, Any]]) -> dict[str, int]:
    dist: dict[str, int] = {}
    for item in scored:
        preset = str(item.get("preset") or "unknown")
        dist[preset] = dist.get(preset, 0) + 1
    return dist


def get_scored_materials(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    data = load_scores_cache(cfg)
    mats = list(data.get("materials") or [])
    if mats:
        return mats
    return score_materials(cfg, refresh=True).get("top_scores") or []
