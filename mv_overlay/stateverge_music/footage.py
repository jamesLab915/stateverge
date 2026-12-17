from __future__ import annotations

import json
import random
import re
import subprocess
from pathlib import Path
from typing import Any, Iterator

from stateverge_music.config import load_config
from stateverge.media_identity import History, safe_path
from utils.storage_roots import resolve_media_path

CONTENT_IDENTITY_VERSION = 1

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv"}

_DRIVING_PATH_RE = re.compile(
    r"(?:^|[/\\])(?:driving|dashcam|dash_cam|car_cam|highway|fdr|bqe)(?:[/\\]|[_\-.]|$)|"
    r"(?:drive|driving|dashcam|dashboard|dash_cam|car_cam|windshield|night_drive|city_drive|highway|freeway|fdr_drive|bqe)",
    re.I,
)

# Burned-in subs / MV pipeline outputs / concat exports — never reuse as B-roll.
_BURNED_IN_NAME_RE = re.compile(
    r"(?:^|[_\-.])(?:subtitled|final|composed|watermarked|shorts|captioned|overlay)(?:[_\-.]|$)|"
    r"stateverge_music_mvs|(?:^|[_\-.])(?:james_sv|fiona_sv)_[^/\\]+(?:subtitled|final|composed)|"
    r"(?:worship|_mix|music_only|rnb_music|fade_join)",
    re.I,
)

# Whole trees that must never be scanned as raw footage roots.
_FORBIDDEN_SCAN_ROOT_NAMES = frozenset(
    {
        "renders",
        "stateverge_music_mvs",
        "stateverge_music_mvs_v2",
        "stateverge_music_mvs_v3_zh",
        "shorts",
        "publish_pack",
        "_bad_corrupt_outputs",
    }
)


def _ffprobe_json(path: Path) -> dict[str, Any] | None:
    try:
        r = subprocess.run(
            ["ffprobe", "-protocol_whitelist", "file", "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode != 0:
            return None
        return json.loads(r.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return None


def _video_dims(probe: dict[str, Any]) -> tuple[int, int, float]:
    for s in probe.get("streams") or []:
        if s.get("codec_type") != "video":
            continue
        w, h = int(s.get("width") or 0), int(s.get("height") or 0)
        rot = int(s.get("tags", {}).get("rotate") or 0)
        if rot in (90, 270):
            w, h = h, w
        dur = float(probe.get("format", {}).get("duration") or s.get("duration") or 0)
        return w, h, dur
    return 0, 0, 0.0


def _resolve_key(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path.expanduser())


def _add_path(target: set[str], raw: str) -> None:
    text = str(raw or "").strip()
    if not text:
        return
    p = Path(text).expanduser()
    target.add(_resolve_key(p))
    target.add(text)


def _collect_videos_under(root: Path, *, max_files: int = 5000) -> set[str]:
    out: set[str] = set()
    if not root.is_dir():
        return out
    count = 0
    for p in root.rglob("*"):
        if count >= max_files:
            break
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in VIDEO_EXT:
            continue
        out.add(_resolve_key(p))
        count += 1
    return out


def _default_forbidden_roots(cfg: dict[str, Any]) -> list[Path]:
    roots: list[Path] = []
    output_dir = Path(str(cfg.get("output_dir") or "")).expanduser()
    if output_dir.is_dir():
        roots.append(output_dir)
    repo = Path(str(cfg.get("stateverge_repo") or "")).expanduser()
    for rel in (
        "renders/stateverge_music_mvs",
        "renders/stateverge_music_mvs_v2",
        "renders/stateverge_music_mvs_v3_zh",
    ):
        for base in (Path("/Volumes/SV_CACHE"), repo):
            p = (base / rel).expanduser()
            if p.is_dir():
                roots.append(p)
    return roots


def _load_forbidden_roots(cfg: dict[str, Any]) -> list[Path]:
    roots = _default_forbidden_roots(cfg)
    seen = {_resolve_key(p) for p in roots}
    for raw in cfg.get("forbidden_footage_roots") or []:
        p = Path(str(raw)).expanduser()
        key = _resolve_key(p)
        if key not in seen and p.exists():
            roots.append(p)
            seen.add(key)
    return roots


def _load_mv_artifact_paths(cfg: dict[str, Any]) -> set[str]:
    artifacts: set[str] = set()
    for root in _load_forbidden_roots(cfg):
        artifacts.update(_collect_videos_under(root))
    return artifacts


def _load_published_paths() -> set[str]:
    cfg = load_config()
    published: set[str] = set()
    for raw in cfg.get("published_index_paths") or []:
        p = Path(str(raw)).expanduser()
        if p.is_file() and p.suffix == ".jsonl":
            try:
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ValueError("invalid publication index") from exc
                    for k in (
                        "path",
                        "source_path",
                        "video_path",
                        "canonical_path",
                        "final_video",
                        "composed_video",
                        "subtitled_video",
                        "output_video",
                    ):
                        v = str(row.get(k) or "").strip()
                        if v:
                            _add_path(published, v)
            except OSError as exc:
                raise ValueError("unavailable publication index") from exc
        elif p.is_dir():
            for rj in p.glob("*/shorts_job_result.json"):
                try:
                    row = json.loads(rj.read_text(encoding="utf-8"))
                    for src in row.get("source_paths") or row.get("selected_assets") or []:
                        _add_path(published, str(src))
                    ov = str(row.get("output_video") or "")
                    if ov:
                        _add_path(published, ov)
                except (OSError, json.JSONDecodeError) as exc:
                    raise ValueError("invalid publication metadata") from exc
            for mp4 in p.rglob("*.mp4"):
                _add_path(published, str(mp4))
        else:
            raise ValueError("missing publication index")
    return published


def _load_ledger_footage_paths() -> set[str]:
    """MV outputs + source clips already used in any render — do not reuse as B-roll."""
    from stateverge_music.ledger import ledger_path

    used: set[str] = set()
    p = ledger_path()
    if not p.is_file():
        raise ValueError("missing history")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("invalid history") from exc
    if not isinstance(data.get("entries"), dict):
        raise ValueError("invalid history")
    for row in (data.get("entries") or {}).values():
        state = str(row.get("state") or "").lower()
        for key in ("composed_video", "subtitled_video", "final_video"):
            v = str(row.get(key) or "").strip()
            if v:
                _add_path(used, v)
        # Clips used in published (or any finalized) MV must not re-enter the pool.
        if state in ("uploaded", "finalized", "subtitled", "composed") or row.get("footage_segments"):
            for seg in row.get("footage_segments") or []:
                if isinstance(seg, dict):
                    v = str(seg.get("path") or "").strip()
                else:
                    v = str(seg or "").strip()
                if v:
                    _add_path(used, v)
    return used


def _is_burned_in_footage(path: Path) -> bool:
    text = f"{path.name} {path.as_posix()}"
    return bool(_BURNED_IN_NAME_RE.search(text))


def _is_under_forbidden_root(path: Path, forbidden_roots: list[Path]) -> bool:
    key = _resolve_key(path)
    for root in forbidden_roots:
        try:
            path.resolve().relative_to(root.resolve())
            return True
        except (ValueError, OSError):
            if key.startswith(_resolve_key(root)):
                return True
    return False


def _normalize_source_roots(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    forbidden = _load_forbidden_roots(cfg)
    forbidden_keys = {_resolve_key(p) for p in forbidden}
    roots: list[dict[str, Any]] = []
    for i, raw in enumerate(cfg.get("video_source_dirs") or []):
        if isinstance(raw, str):
            spec = {
                "path": raw,
                "root_only": True,
                "exclude_subdirs": [],
                "priority_boost": max(0, 1 - i),
            }
        elif isinstance(raw, dict):
            exclude = [str(x).strip().lower() for x in (raw.get("exclude_subdirs") or []) if str(x).strip()]
            spec = {
                "path": str(raw.get("path") or ""),
                "root_only": bool(raw.get("root_only", True)),
                "exclude_subdirs": exclude,
                "priority_boost": int(
                    raw.get("priority_boost") if raw.get("priority_boost") is not None else max(0, 1 - i)
                ),
            }
        else:
            continue
        root = Path(str(spec["path"])).expanduser()
        if not root.is_dir():
            continue
        if _resolve_key(root) in forbidden_keys or _is_under_forbidden_root(root, forbidden):
            continue
        if root.name.lower() in _FORBIDDEN_SCAN_ROOT_NAMES and "iphone" not in root.name.lower():
            # Skip e.g. /Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/renders as a scan root.
            if root.name.lower() == "renders":
                continue
        roots.append(spec)
    return roots


def _is_excluded_subpath(root: Path, path: Path, exclude_dir_names: set[str]) -> bool:
    if not exclude_dir_names:
        return False
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    return any(part.lower() in exclude_dir_names for part in rel.parts[:-1])


def _is_driving_footage(path: Path) -> bool:
    cfg = load_config()
    if not bool(cfg.get("exclude_driving_footage")):
        return False
    return bool(_DRIVING_PATH_RE.search(path.as_posix()))


def _iter_video_files(
    root: Path,
    *,
    root_only: bool,
    exclude_dir_names: set[str],
) -> Iterator[Path]:
    if root_only:
        candidates = root.iterdir()
    else:
        candidates = root.rglob("*")
    for p in candidates:
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in VIDEO_EXT:
            continue
        if root_only and p.parent.resolve() != root.resolve():
            continue
        if _is_excluded_subpath(root, p, exclude_dir_names):
            continue
        if _is_driving_footage(p):
            continue
        yield p


def scan_landscape_clips(*, max_per_root: int = 400, index=None) -> list[dict[str, Any]]:
    cfg = load_config()
    published = _load_published_paths()
    ledger_used = _load_ledger_footage_paths()
    artifacts = _load_mv_artifact_paths(cfg)
    forbidden_roots = _load_forbidden_roots(cfg)
    history = History(published | ledger_used | artifacts, resolve_media_path,
                      index.protected() if index is not None else ())
    clips: list[dict[str, Any]] = []
    for spec in _normalize_source_roots(cfg):
        root = Path(str(spec["path"])).expanduser()
        if not root.is_dir():
            continue
        exclude = {str(x).lower() for x in (spec.get("exclude_subdirs") or [])}
        scanned = 0
        for p in _iter_video_files(root, root_only=bool(spec.get("root_only")), exclude_dir_names=exclude):
            if scanned >= max_per_root:
                break
            try:
                real = safe_path(p, root)
                if any(_is_burned_in_footage(q) or _is_under_forbidden_root(q, forbidden_roots)
                       or _is_driving_footage(q) for q in (p, real)):
                    continue
                if _is_excluded_subpath(root.resolve(), real, exclude):
                    continue
                if real in history.paths or (index is not None and index.on_hold(real)):
                    continue
                scanned += 1
                probe = _ffprobe_json(real)
                if not probe:
                    continue
                w, h, dur = _video_dims(probe)
                if history.classify(p, root, (w, h, dur)) != "AVAILABLE":
                    continue
            except (OSError, ValueError, TypeError, RuntimeError):
                continue
            priority = int(spec.get("priority_boost") or 0)
            if dur >= 120:
                priority += 1
            clips.append(
                {
                    "path": real,
                    "duration": dur,
                    "width": w,
                    "height": h,
                    "priority": priority,
                    "published": False,
                    "source_root": root.name,
                }
            )
    clips.sort(key=lambda c: (-int(c["priority"]), -float(c["duration"])))
    return clips


def pick_clips_for_duration(
    clips: list[dict[str, Any]],
    target_seconds: float,
    *,
    rng: random.Random,
    max_segments: int = 6,
) -> list[dict[str, Any]]:
    if not clips:
        return []
    pool = clips[: max(20, min(80, len(clips)))]
    weights = [max(1, int(c.get("priority") or 1)) for c in pool]
    chosen: list[dict[str, Any]] = []
    remaining = max(8.0, target_seconds)
    while remaining > 0.5 and len(chosen) < max_segments:
        c = rng.choices(pool, weights=weights, k=1)[0]
        seg = min(float(c["duration"]), max(12.0, remaining / max(1, max_segments - len(chosen))))
        seg = min(seg, float(c["duration"]))
        start_max = max(0.0, float(c["duration"]) - seg - 0.5)
        start = 0.0 if start_max <= 0 else rng.uniform(0.0, start_max)
        chosen.append({**c, "segment_start": start, "segment_duration": seg})
        remaining -= seg
    if not chosen:
        c = rng.choice(pool)
        seg = min(float(c["duration"]), target_seconds)
        chosen.append({**c, "segment_start": 0.0, "segment_duration": seg})
    return chosen
