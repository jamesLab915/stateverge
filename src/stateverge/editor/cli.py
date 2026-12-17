"""CLI for StateVerge Editor V2."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from stateverge.editor.pipeline import analyze_video, plan_video, status
from stateverge.editor.qc_v2 import edit_qc
from stateverge.editor.render_adapter import render_preview_from_edl
from stateverge.editor.config import artifacts_dir, load_editor_config
from stateverge.autonomous.media_probe import asset_id_for, probe
from stateverge.autonomous.config import repo_root
from stateverge.geo.paths import geo_root

try:
    from utils.storage_roots import raw_inbox_dirs, resolve_media_path
except Exception:  # pragma: no cover
    def resolve_media_path(path):  # type: ignore
        return Path(path)

    def raw_inbox_dirs():  # type: ignore
        return []


def _resolve_video(arg: str) -> Path:
    p = Path(arg)
    if p.is_file():
        return p
    raise SystemExit(f"video not found: {arg}")


def _dji_hour(stem: str) -> int | None:
    for part in stem.split("_"):
        if part.isdigit() and len(part) >= 10:
            try:
                return int(part[8:10])
            except Exception:
                return None
    return None


def _geo_tagged_candidates() -> list[tuple[str, Path]]:
    """Prefer real geo-understood assets with truthy bridge/tunnel fields (not null JSON keys)."""
    out: list[tuple[str, Path]] = []
    side = geo_root(repo_root()) / "sidecars"
    if not side.is_dir():
        return out
    for p in sorted(side.glob("*.geo.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        src = resolve_media_path(Path(str(d.get("source") or "")))
        if not src.is_file():
            continue
        has_bridge = False
        has_tunnel = False
        for row in d.get("timeline") or []:
            if row.get("bridge"):
                has_bridge = True
            if row.get("tunnel"):
                has_tunnel = True
        for lm in d.get("landmarks") or []:
            name = str(lm.get("name") or "").lower()
            if "bridge" in name:
                has_bridge = True
            if "tunnel" in name:
                has_tunnel = True
        if has_bridge and has_tunnel:
            out.append(("bridge_tunnel", src))
        elif has_bridge:
            out.append(("bridge", src))
        elif has_tunnel:
            out.append(("tunnel", src))
        else:
            road = str((d.get("summary") or {}).get("primary_route") or "").lower()
            if any(k in road for k in ("highway", "express", "parkway", "fdr", "bqe")):
                out.append(("highway", src))
    return out


def select_validation_videos(limit: int = 5) -> list[tuple[str, Path]]:
    """Select diverse real driving videos (geo first, then DJI library)."""
    picked: list[tuple[str, Path]] = []
    used: set[str] = set()

    def add(kind: str, path: Path) -> None:
        key = str(path.resolve())
        if key in used or not path.is_file():
            return
        if len(picked) >= limit:
            return
        used.add(key)
        picked.append((kind, path))

    # 1) geo-tagged bridge/tunnel/highway — one of each kind max
    seen_kinds: set[str] = set()
    for kind, path in _geo_tagged_candidates():
        label = "bridge" if "bridge" in kind else ("tunnel" if "tunnel" in kind else kind)
        if label in seen_kinds:
            continue
        # Prefer distinct tunnel file when blob has tunnel but we already took a bridge
        if label == "bridge" and "tunnel" in kind:
            add("bridge", path)
            seen_kinds.add("bridge")
        else:
            add(label, path)
            seen_kinds.add(label)
        if len(seen_kinds) >= 3:
            break

    # 2) scan libraries for night / day / city
    roots = list(raw_inbox_dirs()) or [
        Path("/Volumes/SV_CACHE/DJI_素材库"),
        Path("/Volumes/SV_BACKUP/DJI_素材库"),
    ]
    videos: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if p.suffix.lower() in {".mp4", ".mov", ".m4v"} and not p.name.startswith("."):
                videos.append(p)
            if len(videos) >= 400:
                break
        if len(videos) >= 400:
            break

    buckets: dict[str, list[Path]] = {
        "night": [], "day": [], "city": [], "highway": [], "rain": [],
    }
    for p in videos:
        name = p.name.lower()
        blob = str(p).lower()
        hour = _dji_hour(p.stem)
        if "rain" in name or "雨" in name:
            buckets["rain"].append(p)
        if hour is not None and (hour >= 19 or hour < 6):
            buckets["night"].append(p)
        elif any(k in blob for k in ("fdr", "bqe", "highway", "express", "parkway")):
            buckets["highway"].append(p)
        elif hour is not None and 10 <= hour <= 16:
            buckets["day"].append(p)
        else:
            buckets["city"].append(p)

    for kind in ("night", "day", "city", "highway", "rain", "tunnel"):
        for p in buckets.get(kind) or []:
            add(kind if kind != "rain" else "night_rain", p)
            break
        if len(picked) >= limit:
            break

    for p in videos:
        add("other", p)
        if len(picked) >= limit:
            break
    return picked[:limit]


def cmd_test(limit: int = 5, render_preview: bool = False) -> dict:
    """Pick up to `limit` diverse real videos and run Editor V2 plan."""
    picked = select_validation_videos(limit=limit)
    results = []
    for kind, path in picked:
        pr = probe(path)
        dur = float(pr.get("duration_sec") or 0)
        # Sparse real frame samples for validation (not mock)
        stride = 12 if dur > 900 else (8 if dur > 400 else 5)
        report = plan_video(
            path,
            sample_frames=True,
            frame_stride=stride,
            render_preview=False,
            max_preview_sec=30.0,
        )
        report["test_bucket"] = kind
        report["probe"] = {
            "duration_sec": pr.get("duration_sec"),
            "width": pr.get("width"),
            "height": pr.get("height"),
            "fps": pr.get("fps"),
            "codec": pr.get("codec"),
            "size_bytes": pr.get("size_bytes"),
        }
        results.append(report)
    return {
        "ok": all(r.get("ok") for r in results) and len(results) == limit,
        "count": len(results),
        "selected": [{"bucket": k, "path": str(p)} for k, p in picked],
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge Editor V2")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_an = sub.add_parser("analyze", help="Build Scene DNA")
    p_an.add_argument("video")
    p_an.add_argument("--frames", action="store_true", help="Sample frames for visual quality")
    p_an.add_argument("--stride", type=int, default=3)

    p_pl = sub.add_parser("plan", help="Scene DNA → scores → EDL")
    p_pl.add_argument("video")
    p_pl.add_argument("--frames", action="store_true")
    p_pl.add_argument("--preview", action="store_true")
    p_pl.add_argument("--preview-sec", type=float, default=45.0)

    p_pr = sub.add_parser("preview", help="Render FFmpeg preview from existing EDL")
    p_pr.add_argument("video")
    p_pr.add_argument("--max-sec", type=float, default=600.0)

    p_qc = sub.add_parser("qc", help="QC existing edit_plan")
    p_qc.add_argument("video")

    sub.add_parser("status")
    p_te = sub.add_parser("test", help="Run on up to N diverse videos")
    p_te.add_argument("--limit", type=int, default=5)
    p_te.add_argument("--preview", action="store_true")
    sub.add_parser("benchmark", help="Alias of test --limit 5")

    args = ap.parse_args(argv)

    if args.cmd == "status":
        print(json.dumps(status(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "benchmark":
        out = cmd_test(limit=5, render_preview=False)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("ok") else 1
    if args.cmd == "test":
        out = cmd_test(limit=int(args.limit), render_preview=bool(args.preview))
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("ok") else 1
    if args.cmd == "analyze":
        out = analyze_video(_resolve_video(args.video), sample_frames=bool(args.frames), frame_stride=int(args.stride))
        slim = {k: out[k] for k in out if k != "dna"} if out.get("dna") else out
        print(json.dumps(slim, indent=2, ensure_ascii=False))
        return 0 if out.get("ok") else 1
    if args.cmd == "plan":
        out = plan_video(
            _resolve_video(args.video),
            sample_frames=bool(args.frames),
            render_preview=bool(args.preview),
            max_preview_sec=float(args.preview_sec),
        )
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("ok") else 1
    if args.cmd == "preview":
        path = _resolve_video(args.video)
        aid = asset_id_for(path)
        cfg = load_editor_config()
        plan_path = artifacts_dir(aid, cfg) / "edit_plan.json"
        if not plan_path.is_file():
            out = plan_video(path, sample_frames=True, frame_stride=8, render_preview=True, max_preview_sec=float(args.max_sec))
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0 if out.get("ok") else 1
        edl = json.loads(plan_path.read_text(encoding="utf-8"))
        prev = render_preview_from_edl(path, edl, max_preview_sec=float(args.max_sec), cfg=cfg)
        print(json.dumps(prev, indent=2, ensure_ascii=False))
        return 0 if prev.get("ok") else 1
    if args.cmd == "qc":
        path = _resolve_video(args.video)
        aid = asset_id_for(path)
        cfg = load_editor_config()
        plan_path = artifacts_dir(aid, cfg) / "edit_plan.json"
        if not plan_path.is_file():
            print(json.dumps({"ok": False, "error_code": "EDL_MISSING"}))
            return 1
        edl = json.loads(plan_path.read_text(encoding="utf-8"))
        preview = artifacts_dir(aid, cfg) / "preview.mp4"
        qc = edit_qc(edl=edl, preview_path=preview if preview.is_file() else None, cfg=cfg)
        print(json.dumps(qc, indent=2, ensure_ascii=False))
        return 0 if qc.get("status") != "FAIL" else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
