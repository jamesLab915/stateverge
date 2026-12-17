#!/usr/bin/env python3
"""Generate + set custom thumbnails for the emotion compilations.

Grabs a frame from each compilation, darkens it, overlays the emotion
thumbnail text (big) plus a short duration/use-case line, writes a 1280x720
JPEG, then uploads it as the video's custom thumbnail.

Usage:
    set_compilation_thumbnails.py [--apply] [--only en_sleep,zh_missing]
Default is a dry run (just renders the JPEGs).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
for p in (str(REPO), str(REPO / "scripts"), str(REPO / "scripts" / "nyc_auto")):
    if p not in sys.path:
        sys.path.insert(0, p)

from update_published_titles import CHANNELS as TOK_CHANNELS, _service  # noqa: E402

COMP_DIR = Path("/Volumes/SV_CACHE/renders/emotion_compilations")
RESULTS = COMP_DIR / "upload_results.json"
THUMB_DIR = COMP_DIR / "thumbnails"

FONT_LATIN = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
W, H = 1280, 720

SUBLINE = {"en": "1 HOUR \u00b7 WORSHIP & PRAYER", "pd": "1 HOUR \u00b7 CLASSICAL", "zh": "\u4e00\u5c0f\u65f6 \u00b7 \u7eaf\u97f3\u4e50"}


def _render(video: Path, big: str, sub: str, ch: str, out: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFont
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    cjk = ch == "zh"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame = out.with_suffix(".frame.jpg")
    vf = ("scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
          "eq=brightness=-0.10:saturation=1.12,drawbox=x=0:y=0:w=1280:h=720:color=black@0.40:t=fill")
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", "300", "-i", str(video), "-frames:v", "1", "-vf", vf, "-q:v", "2", str(frame)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not frame.is_file():
        print(f"  FFMPEG ERR: {r.stderr.strip()[:300]}")
        return False

    big_fs = 150 if cjk else (78 if len(big) > 12 else 108)
    sub_fs = 56 if cjk else 48
    big_font = ImageFont.truetype(FONT_CJK if cjk else FONT_LATIN, big_fs, index=0)
    sub_font = ImageFont.truetype(FONT_CJK if cjk else FONT_LATIN, sub_fs, index=0)
    img = Image.open(frame).convert("RGB")
    d = ImageDraw.Draw(img)
    d.text((W / 2, H / 2 - 36), big, font=big_font, fill="white", anchor="mm",
           stroke_width=7, stroke_fill=(0, 0, 0))
    d.text((W / 2, H / 2 + 96), sub, font=sub_font, fill=(240, 240, 240), anchor="mm",
           stroke_width=4, stroke_fill=(0, 0, 0))
    img.save(out, "JPEG", quality=90)
    frame.unlink(missing_ok=True)
    return out.is_file()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = {r["key"]: r for r in json.loads(RESULTS.read_text())}
    svc: dict[str, object] = {}

    for mp in sorted(COMP_DIR.glob("*_upload_meta.json")):
        meta = json.loads(mp.read_text())
        ch, bucket = meta["channel"], meta["emotion"]
        key = f"{ch}_{bucket}"
        if only and key not in only:
            continue
        res = results.get(key)
        big = str(meta.get("thumbnail_text") or "").strip()
        video = Path(meta.get("final_video") or "")
        out = THUMB_DIR / f"{key}.jpg"
        print(f"\n##### {key}  text='{big}'")
        if not (video.is_file() and big):
            print("  skip (missing video/text)")
            continue
        if not _render(video, big, SUBLINE.get(ch, "1 HOUR"), ch, out):
            print("  render failed")
            continue
        print(f"  thumbnail -> {out}")
        if args.apply and res and res.get("status") == "uploaded":
            from googleapiclient.http import MediaFileUpload
            yt = svc.get(ch) or _service(TOK_CHANNELS[ch]["token"])
            svc[ch] = yt
            try:
                yt.thumbnails().set(videoId=res["video_id"],
                                    media_body=MediaFileUpload(str(out), mimetype="image/jpeg")).execute()
                print(f"  SET thumbnail on {res['video_id']}")
            except Exception as exc:  # noqa: BLE001
                print(f"  WARN thumbnail set failed: {exc}")

    print(f"\n{'APPLIED' if args.apply else 'DRY RUN'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
