#!/usr/bin/env python3
"""Upload the 12 StateVerge V4 ZH healing player-card videos to
StateVerge Music 恩典之家 (token_music_zh_graceroom.json)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CATALOG = Path(__file__).parent / "stateverge_music_v4_zh_catalog.json"
VIDEO_DIR = Path("/Volumes/SV_CACHE/renders/stateverge_music_v4_zh_player")
TOKEN = REPO / "data/youtube/token_music_zh_graceroom.json"
UPLOAD_SCRIPT = REPO / "scripts/nyc_auto/youtube_upload_direct_music_zh.py"
PYTHON = REPO / ".venv-youtube/bin/python3"

TAGS = "恩典之家,治愈音乐,国语音乐,原创音乐,华语音乐,StateVerge,healing music,ambient healing"


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    variants = catalog[0]["prompt_variants"]

    results = []
    for idx, variant in enumerate(variants, start=1):
        title = variant["title"]
        quotes = variant.get("quotes") or []
        video_path = VIDEO_DIR / f"{idx:02d}_{title}.mp4"
        thumb_path = VIDEO_DIR / f"{idx:02d}_{title}_thumb.jpg"
        if not video_path.is_file():
            print(f"SKIP {idx}: missing {video_path}")
            continue

        yt_title = f"「{title}」· 国语疗愈音乐 · 恩典之家"
        desc_lines = [f"{title} · 恩典之家 · 国语疗愈音乐", ""]
        desc_lines.extend(quotes[:6])
        desc_lines.append("")
        desc_lines.append("恩典之家 · 原创国语人声疗愈音乐")
        description = "\n".join(desc_lines)

        cmd = [
            str(PYTHON), str(UPLOAD_SCRIPT),
            "--video", str(video_path),
            "--title", yt_title,
            "--description", description,
            "--tags", TAGS,
            "--thumbnail", str(thumb_path),
            "--privacy", "unlisted",
        ]
        print(f"\n=== [{idx:02d}/12] {title} ===")
        r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True)
        print(r.stdout[-2000:])
        if r.returncode != 0:
            print(f"FAILED (exit {r.returncode}):", r.stderr[-2000:], file=sys.stderr)
            results.append((title, "FAILED"))
        else:
            results.append((title, "OK"))

    print("\n=== SUMMARY ===")
    for title, status in results:
        print(f"  {status:8} {title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
