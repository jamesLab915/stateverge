#!/usr/bin/env python3
"""
StateVerge Classic Pipeline v2
公共领域经典歌曲 MV 自动化生产流程
修复：标题对齐检查 + 未匹配曲目警告
"""

import csv
import json
import os
from datetime import datetime

CLASSIC_LIBRARY = "classic_library.csv"
SUNO_PROMPTS = "suno_prompts.json"
YT_TEMPLATES = "youtube_templates.json"
OUTPUT_DIR = "output"
LOG_FILE = "pipeline_log.json"


def load_library():
    songs = []
    with open(CLASSIC_LIBRARY, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            songs.append(row)
    return songs


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def check_alignment(songs, prompts):
    """检查 CSV 标题与 prompt 库是否完全对齐，打印不匹配项"""
    csv_titles = {s['title'].strip() for s in songs}
    prompt_keys = set(prompts.keys())
    missing_prompts = csv_titles - prompt_keys
    extra_prompts = prompt_keys - csv_titles
    if missing_prompts:
        print(f"⚠️  CSV 有但 prompt 库缺少（无法生成 Suno 任务）：{missing_prompts}")
    if extra_prompts:
        print(f"⚠️  Prompt 库有但 CSV 缺少（不会被处理）：{extra_prompts}")
    if not missing_prompts and not extra_prompts:
        print("✅ 标题对齐检查通过：20首全部匹配")


def generate_suno_tasks(songs, prompts):
    tasks = []
    for song in songs:
        if song.get('status', '').strip() != 'pending':
            continue
        title = song['title'].strip()
        song_prompts = prompts.get(title, {})
        if not song_prompts:
            print(f"   跳过（无 prompt）：{title}")
            continue
        for version_key, prompt_text in song_prompts.items():
            tasks.append({
                "song": title,
                "version": version_key,
                "prompt": prompt_text,
                "scene": song.get('scene_match', ''),
                "style": song.get('style', ''),
                "composer": song.get('original_composer', ''),
                "timestamp": datetime.now().isoformat()
            })
    return tasks


def generate_yt_metadata(songs, templates):
    metadata = []
    for song in songs:
        title = song['title'].strip()
        examples = templates.get('title_examples', {}).get(title, [
            f"{title} | New York City | Relaxing Music",
            f"{title} — Lo-Fi Cover | NYC 4K | Study Music"
        ])
        tags = (
            templates.get('tags_base', []) +
            templates.get('tags_per_song', {}).get(title, [])
        )
        desc_vars = {
            "song_title": title,
            "original_composer": song.get('original_composer', ''),
            "year": song.get('year', ''),
            "style": song.get('style', ''),
            "location": song.get('scene_match', 'New York City'),
            "song_no_space": title.replace(' ', '').replace('.', '')
        }
        description = templates.get('description_template', '').format(
            chapters="", **desc_vars
        )
        metadata.append({
            "song": title,
            "title_options": examples,
            "tags": tags,
            "description": description
        })
    return metadata


def run_pipeline():
    print("=== StateVerge Classic Pipeline v2 ===\n")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    songs = load_library()
    prompts = load_json(SUNO_PROMPTS)
    templates = load_json(YT_TEMPLATES)

    print(f"📋 曲目总数：{len(songs)} 首")
    check_alignment(songs, prompts)
    print()

    pending = [s for s in songs if s.get('status', '').strip() == 'pending']
    print(f"⏳ 待处理：{len(pending)} 首\n")

    suno_tasks = generate_suno_tasks(pending, prompts)
    yt_metadata = generate_yt_metadata(pending, templates)

    suno_out = os.path.join(OUTPUT_DIR, "suno_tasks.json")
    yt_out = os.path.join(OUTPUT_DIR, "youtube_metadata.json")

    with open(suno_out, 'w', encoding='utf-8') as f:
        json.dump(suno_tasks, f, ensure_ascii=False, indent=2)

    with open(yt_out, 'w', encoding='utf-8') as f:
        json.dump(yt_metadata, f, ensure_ascii=False, indent=2)

    log = {
        "run_time": datetime.now().isoformat(),
        "version": "v2",
        "total_songs": len(songs),
        "pending_songs": len(pending),
        "suno_tasks_generated": len(suno_tasks),
        "yt_metadata_generated": len(yt_metadata),
        "output_files": [suno_out, yt_out]
    }
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    print(f"✅ Suno 任务：{len(suno_tasks)} 个 → {suno_out}")
    print(f"✅ YouTube 元数据：{len(yt_metadata)} 首 → {yt_out}")
    print(f"📄 日志：{LOG_FILE}")


if __name__ == "__main__":
    run_pipeline()
