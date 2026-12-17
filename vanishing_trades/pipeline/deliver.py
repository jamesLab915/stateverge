"""成品打包 —— 将成片、封面、元数据等复制到 data/deliverables/<trade>/<lang>/。"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings
from pipeline.log import get_logger

log = get_logger("deliver")

_BUNDLE_FILES = (
    ("final.mp4", "video"),
    ("thumbnail.jpg", "thumbnail"),
    ("thumbnail_source.jpg", "thumbnail_source"),
    ("visual_manifest.json", "visual_manifest"),
    ("quality_report.json", "quality_report"),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _copy_if_exists(src: Path, dest: Path) -> bool:
    if not src.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    return True


def bundle_episode(
    trade: str,
    lang: str,
    *,
    review_id: str | None = None,
    youtube_video_id: str | None = None,
) -> Path:
    """打包单集成品目录，返回 deliverable 根路径。"""
    episode_dir = settings.episode_output_dir_for(trade, lang)
    processed = settings.processed_dir_for(trade)
    deliver_dir = settings.deliverable_dir_for(trade, lang)
    deliver_dir.mkdir(parents=True, exist_ok=True)

    bundled: dict[str, str] = {}

    # 视频：优先 episode/final.mp4，fallback legacy
    video_src = settings.final_video_path_for(trade, lang)
    if not video_src.exists():
        video_src = settings.output_path_for(trade, lang)
    if _copy_if_exists(video_src, deliver_dir / "final.mp4"):
        bundled["video"] = str(deliver_dir / "final.mp4")

    for filename, key in _BUNDLE_FILES:
        if key == "video":
            continue
        src = episode_dir / filename
        if _copy_if_exists(src, deliver_dir / filename):
            bundled[key] = str(deliver_dir / filename)

    # processed 元数据
    for name in (f"metadata_{lang}.json", f"script_{lang}.json"):
        src = processed / name
        if _copy_if_exists(src, deliver_dir / name):
            bundled[name.replace(".json", "")] = str(deliver_dir / name)

    manifest: dict[str, Any] = {
        "trade": trade,
        "lang": lang,
        "bundled_at": _now(),
        "review_id": review_id or "",
        "youtube_video_id": youtube_video_id or "",
        "paths": bundled,
    }
    manifest_path = deliver_dir / "deliver_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    log.info("成品已打包：%s（%d 个文件）", deliver_dir, len(bundled))
    return deliver_dir
