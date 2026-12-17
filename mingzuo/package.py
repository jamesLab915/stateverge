"""产出可上传的发布包：output/<作品>/ 内含 final.mp4 + thumbnail.jpg + youtube_metadata.json。

用法：
  .venv/bin/python package.py 蒙娜丽莎 睡莲 星夜
  .venv/bin/python package.py --shorts 睡莲
"""
import json
import os
import shutil
import sys
import time

import config

os.chdir(config.PROJECT_ROOT)

from artwork_list import ARTWORKS  # noqa: E402
from audio_gen import generate_audio  # noqa: E402
from image_fetch import fetch_artwork_images  # noqa: E402
from script_gen import generate_script  # noqa: E402
from seo import build_metadata  # noqa: E402
from thumbnail import make_thumbnail  # noqa: E402
from video_compose import _probe_duration, compose_video  # noqa: E402


def build_package(artwork_cn: str, shorts: bool = False) -> dict:
    if artwork_cn in ARTWORKS:
        artwork_en, artist, year, museum = ARTWORKS[artwork_cn]
    else:
        artwork_en, artist, year, museum = artwork_cn, "Unknown", "Unknown", "Unknown"

    print(f"\n{'='*55}\n▶ 打包 {artwork_cn} | {artist} | {year}\n{'='*55}")

    script = generate_script(artwork_cn, artist, year, museum)
    images = fetch_artwork_images(artwork_en, artist, artwork_cn)
    print(f"  脚本 {script['char_count']}字 / 图片 {len(images)}张")

    audio = generate_audio(script["plain_text"], artwork_cn)
    audio_duration = _probe_duration(audio)

    long_mp4 = compose_video(images, audio, script["sections"], artwork_cn, artist, year, museum, mode="long")
    if shorts:
        compose_video(images, audio, script["sections"], artwork_cn, artist, year, museum, mode="shorts")

    pkg = os.path.join("output", artwork_cn)
    os.makedirs(pkg, exist_ok=True)
    shutil.copy2(long_mp4, os.path.join(pkg, "final.mp4"))
    if shorts and os.path.exists(f"output/{artwork_cn}_shorts.mp4"):
        shutil.copy2(f"output/{artwork_cn}_shorts.mp4", os.path.join(pkg, "final_shorts.mp4"))

    make_thumbnail(images[0], os.path.join(pkg, "thumbnail.jpg"), artwork_cn, artist)

    meta = build_metadata(artwork_cn, artist, year, museum, script, audio_duration)
    with open(os.path.join(pkg, "youtube_metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(pkg, "script.json"), "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)

    print(f"  ✓ 发布包：{pkg}/")
    print(f"    标题：{meta['youtube_title']}")
    return {"package": pkg, "title": meta["youtube_title"]}


def main(argv: list[str]) -> int:
    shorts = "--shorts" in argv
    names = [a for a in argv if not a.startswith("-")]
    if not names:
        print("用法：python package.py [--shorts] 作品名 [作品名 ...]")
        return 1
    results = []
    for i, name in enumerate(names):
        try:
            results.append(build_package(name, shorts=shorts))
        except Exception as e:
            print(f"❌ {name} 失败：{e}")
        if i < len(names) - 1:
            time.sleep(3)
    print(f"\n完成 {len(results)}/{len(names)} 个发布包。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
