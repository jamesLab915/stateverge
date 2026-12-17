#!/usr/bin/env python3
"""Copy generated holiday pool images from local assets to SV_CACHE _images dirs."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "data/seasonal/holiday_image_prompts/missing_images_manifest.json"
ASSETS = Path.home() / ".cursor/projects/Users-ziweizhang-StateVerge/assets"


def main() -> int:
    if not MANIFEST.is_file():
        print("Run prepare_missing_holiday_images.py first")
        return 1
    items = json.loads(MANIFEST.read_text())
    copied = 0
    for item in items:
        holiday = item["holiday"]
        idx = item["index"]
        dest = Path(item["dest"])
        # Match asset files like holiday_04_*.png
        matches = sorted(ASSETS.glob(f"{holiday}_{idx:02d}_*.png"))
        if not matches:
            matches = sorted(ASSETS.glob(f"holiday_{holiday}_{idx}.png"))
        if not matches:
            print(f"MISSING asset for {holiday} #{idx}")
            continue
        src = matches[0]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dest)
        print(f"OK {src.name} -> {dest}")
        copied += 1
    print(f"copied {copied}/{len(items)}")
    return 0 if copied else 1


if __name__ == "__main__":
    raise SystemExit(main())
