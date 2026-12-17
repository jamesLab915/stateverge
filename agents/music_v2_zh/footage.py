"""Genre-aware footage matching for StateVerge Music V2 Chinese MV."""
from __future__ import annotations

import json
import random
import re
import subprocess
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = _REPO / "config" / "stateverge_music_v2_zh.json"

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv"}

_TAG_ALIASES: dict[str, tuple[str, ...]] = {
    "海边": ("ocean", "coast", "beach", "wave", "harbor", "海"),
    "日落": ("sunset", "dusk", "golden", "黄昏"),
    "公园": ("park", "garden", "tree", "公园"),
    "云海": ("cloud", "mist", "fog", "云"),
    "雨天": ("rain", "wet", "雨"),
    "夜景": ("night", "neon", "夜"),
    "城市灯光": ("city", "lights", "neon", "skyline", "灯"),
    "空旷街道": ("street", "empty", "alley", "街"),
    "渡轮": ("ferry", "harbor", "dock", "渡"),
    "海面": ("ocean", "sea", "water", "海"),
    "远方天际线": ("horizon", "skyline", "天际"),
    "夜晚车流": ("traffic", "highway", "drive", "车流"),
    "日出": ("sunrise", "dawn", "morning", "日出"),
    "海浪": ("wave", "ocean", "surf", "浪"),
    "星空": ("stars", "night", "astro", "星"),
    "山脉": ("mountain", "hill", "peak", "山"),
    "NYC": ("nyc", "manhattan", "new_york", "newyork"),
    "Hoboken": ("hoboken",),
    "Manhattan": ("manhattan",),
    "Brooklyn Bridge": ("brooklyn", "bridge"),
    "深夜": ("midnight", "late", "凌晨"),
    "路灯": ("streetlight", "lamp", "路灯"),
    "钢琴": ("piano",),
    "窗边": ("window", "窗"),
    "晨光": ("morning", "dawn", "晨光"),
    "黄昏": ("dusk", "sunset", "黄昏"),
    "老街": ("alley", "old", "街"),
}


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.is_file():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {}


def _expand_tags(tags: list[str]) -> set[str]:
    out: set[str] = set()
    for t in tags:
        t = str(t).strip().lower()
        if not t:
            continue
        out.add(t)
        for zh, aliases in _TAG_ALIASES.items():
            if zh in t or t in zh:
                out.update(a.lower() for a in aliases)
        if t in _TAG_ALIASES:
            out.update(a.lower() for a in _TAG_ALIASES[t])
    return out


def _path_score(path: Path, wanted: set[str]) -> int:
    text = path.as_posix().lower()
    score = 0
    for tag in wanted:
        if tag and tag in text:
            score += 3
    return score


def _probe_duration(path: Path) -> float:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        return max(0.0, float(r.stdout.strip()))
    except (subprocess.SubprocessError, ValueError, OSError):
        return 0.0


def scan_footage(*, max_per_root: int = 80, probe: bool = True) -> list[dict[str, Any]]:
    cfg = load_config()
    clips: list[dict[str, Any]] = []
    for raw in cfg.get("footage_roots") or []:
        root = Path(str(raw)).expanduser()
        if not root.is_dir():
            continue
        n = 0
        for p in sorted(root.iterdir()) if root.is_dir() else []:
            if n >= max_per_root:
                break
            if not p.is_file() or p.suffix.lower() not in VIDEO_EXT or p.name.startswith("._"):
                continue
            if "music_mvs" in p.as_posix():
                continue
            dur = _probe_duration(p) if probe else 120.0
            if probe and dur < 4:
                continue
            clips.append({"path": p.resolve(), "duration": dur, "name": p.name})
            n += 1
    return clips


def match_footage_for_genre(
    genre_id: str,
    *,
    visual_tags: list[str] | None = None,
    target_seconds: float = 240.0,
    rng: random.Random | None = None,
    probe: bool = False,
) -> list[dict[str, Any]]:
    """Pick scored landscape segments for a genre."""
    from agents.music_v2_zh.genres import get_genre

    g = get_genre(genre_id)
    wanted = _expand_tags(list(visual_tags or g.visual_tags))
    pool = scan_footage(probe=probe)
    if not pool:
        return []

    scored = sorted(pool, key=lambda c: (-_path_score(c["path"], wanted), -c["duration"]))
    top = scored[: max(30, min(80, len(scored)))]
    r = rng or random.Random()
    weights = [max(1, _path_score(c["path"], wanted)) for c in top]
    chosen: list[dict[str, Any]] = []
    remaining = target_seconds
    while remaining > 1 and len(chosen) < 6 and top:
        c = r.choices(top, weights=weights, k=1)[0]
        seg = min(float(c["duration"]), max(15.0, remaining / max(1, 6 - len(chosen))))
        start_max = max(0.0, float(c["duration"]) - seg - 0.5)
        start = 0.0 if start_max <= 0 else r.uniform(0.0, start_max)
        chosen.append({
            "path": str(c["path"]),
            "segment_start": round(start, 2),
            "segment_duration": round(seg, 2),
            "score": _path_score(c["path"], wanted),
        })
        remaining -= seg
    return chosen
