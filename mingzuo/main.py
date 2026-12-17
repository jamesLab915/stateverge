"""《名作背后》自动化生产工具 — 主入口 CLI。

示例：
  python main.py --artwork 蒙娜丽莎 --script-only
  python main.py --artwork 睡莲 --shorts
  python main.py --batch artworks.txt
"""
import concurrent.futures
import os
import time

import click

import config
from artwork_list import ARTWORKS
from audio_gen import generate_audio
from image_fetch import fetch_artwork_images
from script_gen import generate_script
from video_compose import compose_video

# 让相对路径的 cache/output 始终落在项目目录下，无论从哪里调用
os.chdir(config.PROJECT_ROOT)


def process_artwork(artwork_cn: str, script_only=False, audio_only=False, shorts=False):
    if artwork_cn in ARTWORKS:
        artwork_en, artist, year, museum = ARTWORKS[artwork_cn]
    else:
        artwork_en = artwork_cn
        artist, year, museum = "Unknown", "Unknown", "Unknown"
        print(f"⚠ 不在对照表，直接搜索英文名：{artwork_cn}")

    print(f"\n{'='*55}")
    print(f"▶ {artwork_cn}  |  {artist}  |  {year}")
    print(f"  现藏：{museum}")
    print(f"{'='*55}")

    print("\n[1/4] 并行生成脚本 + 抓取图片...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        script_future = executor.submit(generate_script, artwork_cn, artist, year, museum)
        images_future = executor.submit(fetch_artwork_images, artwork_en, artist, artwork_cn)
        script_data = script_future.result()
        images = images_future.result()

    print(f"  ✓ 脚本：{script_data['char_count']}字 / 约{script_data['estimated_minutes']}分钟")
    print(f"  ✓ 图片：{len(images)}张")

    if script_only:
        print(f"\n脚本已保存：./cache/scripts/{artwork_cn}.json")
        print("\n--- 脚本预览 ---")
        print(script_data["full_text"][:300] + "...")
        return

    print("\n[2/4] 生成旁白音频...")
    audio_path = generate_audio(script_data["plain_text"], artwork_cn)
    if audio_only:
        return

    print("\n[3/4] 合成长视频（16:9）...")
    output = compose_video(images, audio_path, script_data["sections"],
                           artwork_cn, artist, year, museum, mode="long")

    if shorts:
        print("\n[4/4] 合成Shorts（9:16）...")
        compose_video(images, audio_path, script_data["sections"],
                      artwork_cn, artist, year, museum, mode="shorts")

    print(f"\n✅ 完成：{artwork_cn} → {output}")


@click.command()
@click.option("--artwork", "-a", help="作品中文名，如：蒙娜丽莎")
@click.option("--batch", "-b", help="批量txt文件，每行一个作品名")
@click.option("--script-only", is_flag=True, help="只生成脚本")
@click.option("--audio-only", is_flag=True, help="只生成音频")
@click.option("--shorts", is_flag=True, help="同时输出Shorts版本")
def main(artwork, batch, script_only, audio_only, shorts):
    """《名作背后》自动化生产工具"""
    if batch:
        with open(batch, encoding="utf-8") as f:
            names = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
        for name in names:
            try:
                process_artwork(name, script_only, audio_only, shorts)
            except Exception as e:
                print(f"❌ {name} 失败：{e}")
            time.sleep(3)
    elif artwork:
        process_artwork(artwork, script_only, audio_only, shorts)
    else:
        click.echo("请指定 --artwork 或 --batch\n示例：python main.py --artwork 蒙娜丽莎")


if __name__ == "__main__":
    main()
