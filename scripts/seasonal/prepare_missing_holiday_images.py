#!/usr/bin/env python3
"""Write image prompt files for missing holiday pool images (keywords 4-5)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import slugify, load_config

RENDER = Path("/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1")
OUT = REPO / "data/seasonal/holiday_image_prompts"


def kw_slug(hk: str, idx: int, kw: str) -> str:
    short = slugify(kw)[:40]
    return f"{hk}_{idx:02d}_{short}"


def main() -> int:
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    missing = []
    for hk in cfg.holiday_keys():
        h = cfg.raw["holidays"][hk]
        kws = list(h.get("image_keywords") or [])
        img_dir = RENDER / hk / "_images"
        img_dir.mkdir(parents=True, exist_ok=True)
        existing = {p.stem for p in img_dir.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}}
        for i in (4, 5):
            if i > len(kws):
                continue
            kw = kws[i - 1]
            stem = kw_slug(hk, i, kw)
            if any(stem in e or e.startswith(f"{hk}_{i:02d}") for e in existing):
                continue
            fname = f"{hk}_{i:02d}_{slugify(kw.split(',')[0])[:30]}.png"
            prompt = (
                f"{kw}. 16:9 cinematic, emotional, YouTube music video quality, "
                f"family friendly, soft light, professional composition, photorealistic, "
                f"no text, no watermark, no logo, no distorted hands, no ugly faces."
            )
            txt = OUT / f"{hk}_{i:02d}.txt"
            txt.write_text(prompt + "\n", encoding="utf-8")
            missing.append({"holiday": hk, "index": i, "filename": fname, "prompt": prompt, "dest": str(img_dir / fname)})
    manifest = OUT / "missing_images_manifest.json"
    manifest.write_text(json.dumps(missing, indent=2, ensure_ascii=False) + "\n")
    print(f"missing images to generate: {len(missing)}")
    print(f"manifest: {manifest}")
    for m in missing:
        print(f"  {m['holiday']} #{m['index']} -> {m['dest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
