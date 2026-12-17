"""Helpers for vertical Short uploads via direct channel upload scripts."""
from __future__ import annotations

from pathlib import Path
from typing import Any

SHORTS_PATH_MARKERS = (
    "music_shorts_deliverables",
    "raw_shorts_deliverables",
    "nyc_hook_shorts_deliverables",
    "/music_shorts/",
    "/raw_shorts/",
)


def path_suggests_shorts(video: Path) -> bool:
    s = str(video.expanduser().resolve()).replace("\\", "/").lower()
    if any(m in s for m in SHORTS_PATH_MARKERS):
        return True
    stem = video.stem.lower()
    if stem.endswith("_short") or "_short_v" in stem:
        return True
    return False


def probe_shorts_format_ok(video: Path) -> bool:
    try:
        from channel_guard import probe_youtube_shorts_format

        return bool(probe_youtube_shorts_format(video).get("shorts_format_ok"))
    except Exception:
        return False


def infer_video_type(video: Path) -> str:
    if path_suggests_shorts(video) or probe_shorts_format_ok(video):
        return "short"
    return "long"


def build_direct_upload_metadata(
    *,
    video: Path,
    title: str,
    description: str,
    tags_line: str,
    privacy: str,
    default_language: str = "",
    upload_surface: str = "",
) -> dict[str, Any]:
    """Write metadata that prevents long-form NYC metadata from overwriting Shorts."""
    tit = (title or "").strip() or video.stem
    desc = (description or "").strip()
    vt = infer_video_type(video)
    tags = [t.strip() for t in (tags_line or "").split(",") if t.strip()]
    if vt == "short":
        if desc and "#shorts" not in desc.lower():
            desc = f"{desc}\n\n#Shorts"
        if "#shorts" not in tit.lower() and len(tit) + 9 <= 100:
            tit = f"{tit} #Shorts"
        if not any(t.lower() == "shorts" for t in tags):
            tags.append("Shorts")
    meta: dict[str, Any] = {
        "video_type": vt,
        "title": tit,
        "description": desc,
        "tags": tags,
        "metadata_generated": True,
        "metadata_generator_version": "shorts_upload_helpers_v1",
        "snippet": {
            "title": tit,
            "description": desc,
            "tags": tags,
            "categoryId": "10",
        },
        "status": {"privacyStatus": privacy},
    }
    if default_language:
        meta["snippet"]["defaultLanguage"] = default_language
    if upload_surface:
        meta["upload_surface"] = upload_surface
    elif vt == "short":
        meta["upload_surface"] = "channel_short"
    return meta


def resolve_upload_channel_type(video: Path, meta: dict[str, Any]) -> str:
    if str(meta.get("video_type") or "").strip().lower() == "short":
        return "short"
    if infer_video_type(video) == "short":
        return "short"
    return "long"
