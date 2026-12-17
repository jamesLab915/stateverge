#!/usr/bin/env python3
"""One-shot health report for StateVerge production pipelines."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

AUDIO_EXT = {".mp3", ".m4a", ".wav", ".flac", ".aac"}
VIDEO_EXT = {".mp4", ".mov", ".m4v"}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _count_files(root: Path, exts: set[str], *, root_only: bool = False) -> int:
    if not root.is_dir():
        return 0
    n = 0
    try:
        it = root.iterdir() if root_only else root.rglob("*")
        for p in it:
            if p.is_file() and not p.name.startswith("._") and p.suffix.lower() in exts:
                n += 1
    except OSError:
        pass
    return n


def _launchd_enabled(label: str) -> bool:
    try:
        r = subprocess.run(
            ["launchctl", "print", f"gui/{subprocess.check_output(['id', '-u'], text=True).strip()}/{label}"],
            capture_output=True,
            text=True,
            timeout=8,
        )
        return r.returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def _music_en_review_stats() -> dict[str, Any]:
    review = Path("/Volumes/SV_CACHE/stateverge_music_review")
    if not review.is_dir():
        return {"mounted": False, "packages": 0}
    pkgs = [p for p in review.iterdir() if p.is_dir() and not p.name.startswith(".")]
    return {"mounted": True, "packages": len(pkgs), "path": str(review)}


def _music_zh_stats() -> dict[str, Any]:
    auto_root = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto")
    out: dict[str, Any] = {"pipeline_root": str(auto_root)}
    try:
        sys.path.insert(0, str(auto_root))
        from stateverge_music.audio_scan import buffer_status, discover_audio_files  # type: ignore

        out["buffer"] = buffer_status()
        out["audio_files"] = len(discover_audio_files())
    except Exception as exc:  # noqa: BLE001
        out["buffer_error"] = str(exc)
        out["audio_files"] = 0
    try:
        from agents.music_v3_zh.audio_root import resolve_zh_audio_root

        root = resolve_zh_audio_root()
        out["audio_root"] = str(root)
        out["audio_root_mounted"] = root.is_dir()
    except Exception as exc:  # noqa: BLE001
        out["audio_root_error"] = str(exc)
    pkg_dir = Path("/Volumes/SV_CACHE/stateverge_music_v3_zh_cache/packages")
    out["metadata_packages"] = _count_files(pkg_dir, {".json"}, root_only=True) if pkg_dir.is_dir() else 0
    renders = Path("/Volumes/SV_CACHE/renders/stateverge_music_mvs_v3_zh")
    out["mv_renders"] = _count_files(renders, VIDEO_EXT) if renders.is_dir() else 0
    return out


def _shorts_stats() -> dict[str, Any]:
    try:
        from utils.shorts_paths import shorts_material_roots

        roots = shorts_material_roots()
        return {
            "material_roots": [str(p) for p in roots],
            "material_videos_root_only": {str(p): _count_files(p, VIDEO_EXT, root_only=True) for p in roots},
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def main() -> int:
    report: dict[str, Any] = {
        "generated_at": _utc(),
        "volumes": {
            "SV_CACHE": Path("/Volumes/SV_CACHE").is_dir(),
            "SV_TRANSFER": Path("/Volumes/SV_TRANSFER").is_dir(),
            "SV_BACKUP": Path("/Volumes/SV_BACKUP").is_dir(),
        },
        "launchagents": {
            "music_en_mv": _launchd_enabled("com.stateverge.music_mv.autopublish"),
            "music_zh_mv": _launchd_enabled("com.stateverge.music_zh_mv.autopublish"),
            "music_zh_idle": _launchd_enabled("com.stateverge.music_zh_mv.idle_prerender"),
            "nyc_long_shorts": _launchd_enabled("com.stateverge.nyc_long_shorts.autopublish"),
        },
        "music_en": _music_en_review_stats(),
        "music_zh": _music_zh_stats(),
        "shorts": _shorts_stats(),
    }

    actions: list[str] = []
    zh = report["music_zh"]
    if int(zh.get("audio_files") or 0) == 0:
        actions.append("P0: 国语 Suno 音频为 0 — 运行 scripts/suno/expand_stateverge_v3_zh_to_300.sh")
    if int(zh.get("mv_renders") or 0) == 0 and int(zh.get("audio_files") or 0) > 0:
        actions.append("P1: 有音频但无 MV — 检查 music_zh_mv idle_prerender / run_mv_pipeline.py --prerender")
    buf = zh.get("buffer") or {}
    if isinstance(buf, dict) and int(buf.get("ready") or 0) == 0:
        actions.append("P1: 国语 upload buffer 为空")
    report["recommended_actions"] = actions

    out_json = Path.home() / "StateVerge_Control_Center" / "logs" / "pipeline_health.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nwritten: {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
