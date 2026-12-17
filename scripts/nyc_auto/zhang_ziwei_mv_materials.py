#!/usr/bin/env python3
"""Resolve MV footage pool for 张子维 — same NYC cinematic logic as StateVerge Music."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from stateverge_paths import CODE_ROOT  # noqa: E402

RULES_PATH = CODE_ROOT / "config" / "zhang_ziwei_mv_scene_rules.json"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv"}


def load_rules() -> dict[str, Any]:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def era_from_song(title: str, *, explicit_era: str = "") -> str:
    if explicit_era:
        for key in ("第一时代", "第二时代", "第三时代"):
            if key in explicit_era:
                return key
    t = title or ""
    era1 = ("高架", "末班", "码头", "江州", "初到", "合租", "加班", "地铁", "PATH")
    era3 = ("天亮了", "归途", "平安", "风暴", "日出", "公路", "海边")
    era2 = ("风停", "路灯", "记得", "来信", "黄昏", "和解")
    if any(k in t for k in era3):
        return "第三时代"
    if any(k in t for k in era2):
        return "第二时代"
    if any(k in t for k in era1):
        return "第一时代"
    return "第一时代"


def resolve_mv_plan(
    *,
    song_title: str,
    era: str = "",
    theme: str = "",
    mv_keywords: list[str] | None = None,
) -> dict[str, Any]:
    """Return footage tags, roots, and render path for one song MV."""
    rules = load_rules()
    era_key = era_from_song(song_title, explicit_era=era)
    pool = (rules.get("era_material_pools") or {}).get(era_key) or {}
    tags = list(pool.get("primary_tags") or [])
    if theme:
        for name, spec in (rules.get("theme_to_footage") or {}).items():
            if theme in name or name in theme:
                tags.extend(spec.get("tags") or [])
    if mv_keywords:
        tags.extend(mv_keywords)

    slug = re.sub(r"[^\w\u4e00-\u9fff]+", "_", song_title).strip("_").lower()[:48] or "untitled"
    render_root = Path(str(rules.get("render_root") or "/Volumes/SV_CACHE/renders/zhang_ziwei_mvs"))
    out_mp4 = render_root / f"ziwei_{slug}_final.mp4"

    return {
        "song_title": song_title,
        "era": era_key,
        "footage_tags": sorted(set(tags)),
        "footage_roots": list(rules.get("footage_roots") or []),
        "suno_categories": list(pool.get("suno_categories") or []),
        "mv_keywords": list(pool.get("mv_keywords") or []),
        "render_output": str(out_mp4),
        "aspect": rules.get("aspect", "16:9"),
        "same_as_music_channel": True,
        "music_render_reference": rules.get("music_render_root_reference"),
    }


def scan_footage_candidates(plan: dict[str, Any], *, limit: int = 40) -> list[Path]:
    tags = [t.lower() for t in plan.get("footage_tags") or []]
    found: list[Path] = []
    for root_s in plan.get("footage_roots") or []:
        root = Path(str(root_s))
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in VIDEO_EXTS:
                continue
            if p.name.startswith("._"):
                continue
            blob = str(p).lower()
            if tags and not any(tag in blob for tag in tags):
                continue
            found.append(p)
            if len(found) >= limit:
                return found
    return found


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--title", required=True, help="Song title 中文")
    ap.add_argument("--era", default="", help="第一时代 / 第二时代 / 第三时代")
    ap.add_argument("--scan", action="store_true", help="List matching footage files")
    args = ap.parse_args()
    plan = resolve_mv_plan(song_title=args.title, era=args.era)
    if args.scan:
        plan["candidates"] = [str(p) for p in scan_footage_candidates(plan)]
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
