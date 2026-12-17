#!/usr/bin/env python3
"""Build a long-form emotion compilation MV for any StateVerge music channel.

Selects the audio that belongs to an emotion bucket, loops it to a target
length, lays it over NYC footage, and writes upload metadata (title /
description / tags) straight from the channel's emotion taxonomy.

Usage:
    build_emotion_compilation.py --channel {en,zh,pd} --emotion <bucket> [--minutes 60]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.music_video_renderer import concat_music_with_crossfade, probe_duration  # noqa: E402
# reuse footage/render helpers from the existing flagship builder
from scripts.music_en.build_healing_grace_compilation import (  # noqa: E402
    _loop_video_to_duration,
    _mux_av,
    _pick_footage,
)

FOOTAGE = ["/Volumes/SV_CACHE/ferry"]
OUT_DIR = Path("/Volumes/SV_CACHE/renders/emotion_compilations")

CHANNELS = {
    "en": {
        "taxonomy": REPO / "config/stateverge_light_emotion_taxonomy.json",
        "kind": "song_members",
        "albums_json": REPO / "data/music_library/en_v2/albums_en.json",
        "tags_brand": ["StateVerge Music", "James-SV", "Fiona-SV", "Faith Music", "Original Music", "NYC Music"],
    },
    "zh": {
        "taxonomy": REPO / "config/stateverge_music_zh_emotion_taxonomy.json",
        "kind": "source_folders",
        "audio_root": Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh"),
        "folder_re": r"sv_v3_zh_(.+?)_\d+",
        "tags_brand": ["StateVerge Music", "华语音乐", "国语音乐", "中文MV", "NYC Music"],
    },
    "pd": {
        "taxonomy": REPO / "config/stateverge_public_domain_classic_emotion_taxonomy.json",
        "kind": "source_folders",
        "audio_root": Path("/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic"),
        "folder_re": None,  # folder name == style key directly
        "tags_brand": ["StateVerge", "Public Domain Classic", "Classical Music", "NYC Music", "4K"],
    },
}


def _load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _en_audio_for_bucket(spec: dict, tax: dict, bucket: str) -> list[Path]:
    songs = tax["songs"]
    members = {n for n, s in songs.items() if s["primary"] == bucket or bucket in s.get("secondary", [])}
    albums = _load(spec["albums_json"])
    paths: list[Path] = []
    for a in albums.get("albums") or []:
        for t in a.get("tracks") or []:
            if str(t.get("title")) in members:
                ap = Path(str(t.get("audio_path") or ""))
                if ap.is_file():
                    paths.append(ap)
    return paths


def _folder_audio_for_bucket(spec: dict, tax: dict, bucket: str) -> list[Path]:
    smap = tax["source_map"]
    root = spec["audio_root"]
    fre = spec.get("folder_re")
    paths: list[Path] = []
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        key = sub.name
        if fre:
            m = re.match(fre, key)
            key = m.group(1) if m else key
        route = smap.get(key)
        if not route:
            continue
        if route.get("primary") == bucket or bucket in route.get("also", []):
            for mp in sorted(sub.glob("*.mp3")):
                if not mp.name.startswith("._"):
                    paths.append(mp.resolve())
    return paths


def _fill_to_target(paths: list[Path], target: float) -> list[Path]:
    if not paths:
        raise SystemExit("No audio selected for this bucket")
    total = sum(probe_duration(p) for p in paths)
    if total <= 0:
        raise SystemExit("Audio probed to 0s")
    reps = max(1, math.ceil(target / total))
    return (paths * reps)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=list(CHANNELS))
    ap.add_argument("--emotion", required=True)
    ap.add_argument("--minutes", type=float, default=60.0)
    args = ap.parse_args()

    spec = CHANNELS[args.channel]
    tax = _load(spec["taxonomy"])
    bucket = args.emotion
    if bucket not in tax["emotions"]:
        raise SystemExit(f"Unknown emotion '{bucket}'. Options: {list(tax['emotions'])}")
    e = tax["emotions"][bucket]
    target = args.minutes * 60.0

    if spec["kind"] == "song_members":
        audio = _en_audio_for_bucket(spec, tax, bucket)
    else:
        audio = _folder_audio_for_bucket(spec, tax, bucket)
    print(f"[{args.channel}/{bucket}] selected {len(audio)} source tracks")
    audio = _fill_to_target(audio, target)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{args.channel}_{bucket}_{int(args.minutes)}m"
    work = OUT_DIR / f".{base}_work"
    work.mkdir(parents=True, exist_ok=True)

    mixed_audio, audio_dur = concat_music_with_crossfade(
        audio, work / f"{base}_audio.m4a", crossfade_sec=2.0, target_duration=target
    )
    print(f"Audio mix: {audio_dur:.1f}s")

    clips = _pick_footage(FOOTAGE, keywords=())
    print(f"Footage clips: {len(clips)}")
    video_only = work / f"{base}_video.mp4"
    _loop_video_to_duration(clips, audio_dur, video_only)

    final = OUT_DIR / f"{base}_final.mp4"
    _mux_av(video_only, mixed_audio, final)
    dur = probe_duration(final)
    print(f"Final: {final} ({dur:.1f}s)")

    # bake chapters (from the exact ordered track list) + a custom thumbnail
    chapters_text = ""
    thumb_path = ""
    try:
        import compilation_assets as CA  # noqa: E402

        chaps = CA.chapters_from_sequence(args.channel, audio, audio_dur, tax, bucket)
        chapters_text = CA.chapters_block(chaps)
        print(f"Chapters: {len(chaps)}")
        tp = OUT_DIR / "thumbnails" / f"{args.channel}_{bucket}.jpg"
        if CA.render_thumbnail(final, str(e.get("thumbnail_text") or ""), args.channel, tp):
            thumb_path = str(tp)
            print(f"Thumbnail: {tp}")
    except Exception as exc:  # noqa: BLE001 — assets are best-effort
        print(f"WARN asset gen: {type(exc).__name__}: {exc}")

    tags = list(dict.fromkeys([*(e.get("search_keywords") or []), *spec["tags_brand"]]))
    meta = {
        "channel": args.channel,
        "emotion": bucket,
        "title": e.get("compilation_title"),
        "description": e.get("compilation_desc"),
        "chapters": chapters_text,
        "thumbnail_text": e.get("thumbnail_text"),
        "thumbnail": thumb_path,
        "playlist_name": e.get("playlist_name"),
        "tags": tags,
        "tags_csv": ",".join(tags),
        "final_video": str(final),
        "duration_sec": round(dur, 1),
        "source_track_count": len(set(str(p) for p in audio)),
    }
    (OUT_DIR / f"{base}_upload_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Upload meta → {OUT_DIR / f'{base}_upload_meta.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
