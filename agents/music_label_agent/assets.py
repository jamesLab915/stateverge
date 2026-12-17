"""RESEARCH_ONLY_ASSET isolation — research assets never enter render/publish."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any


class AssetClass(str, Enum):
    PRODUCTION = "PRODUCTION"
    RESEARCH_ONLY = "RESEARCH_ONLY"


RESEARCH_MARKERS = (
    "/research/",
    "latest_research.json",
    "latest_ai_music_research.json",
    "channel_briefs/",
    "reports/ai_music/",
    "competitor_",
    "top_signals",
)


def classify_asset(path: Path | str, *, meta: dict[str, Any] | None = None) -> AssetClass:
    p = str(path).replace("\\", "/")
    meta = meta or {}
    if meta.get("research_only") or meta.get("asset_class") == "RESEARCH_ONLY":
        return AssetClass.RESEARCH_ONLY
    for m in RESEARCH_MARKERS:
        if m in p:
            return AssetClass.RESEARCH_ONLY
    return AssetClass.PRODUCTION


def assert_production_asset(path: Path | str, *, context: str = "") -> None:
    cls = classify_asset(path)
    if cls == AssetClass.RESEARCH_ONLY:
        raise PermissionError(
            f"RESEARCH_ONLY_ASSET blocked from production pipeline: {path} ({context})"
        )


def tag_research(meta: dict[str, Any]) -> dict[str, Any]:
    out = dict(meta)
    out["asset_class"] = AssetClass.RESEARCH_ONLY.value
    out["research_only"] = True
    return out
