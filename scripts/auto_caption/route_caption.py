#!/usr/bin/env python3
"""
route_caption.py
路线模式：按用户提供的途经点(带时间)生成双语字幕并烧制。
解决 iPhone 只有起始 GPS 点导致字幕雷同的问题。

路线文件 (JSON):
{
  "video": "....MOV",
  "lang": "bilingual" | "zh" | "en",
  "waypoints": [
    {"time": 5, "name_zh": "...", "name_en": "...", "lat": 40.7, "lng": -73.9}
  ]
}

用法:
  python route_caption.py <route.json> [--burn] [--encoder vt|x264] [--out DIR]
不加 --burn 时只生成 .ass/.srt + 预览文案，不重编码（最快）。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from location_knowledge import (
    init_db, find_nearby_knowledge, reverse_geocode,
    generate_caption, generate_caption_from_geo,
)
from extract_gps import get_video_duration

CAPTION_DURATION = 5.0


def caption_for_waypoint(wp: dict, language: str) -> str:
    """为单个途经点生成一种语言的文案（优先知识库，其次地理编码/名称）。"""
    lat, lng = wp.get("lat"), wp.get("lng")
    knowledge = find_nearby_knowledge(lat, lng) if (lat and lng) else None
    geo = reverse_geocode(lat, lng) if (lat and lng) else {}
    # 用途经点自带名字补齐地理信息，保证 AI 有上下文
    geo = dict(geo or {})
    geo.setdefault("road", wp.get("name_en") or wp.get("name_zh") or "")
    geo.setdefault("neighbourhood", wp.get("name_en") or "")

    if knowledge:
        return generate_caption(knowledge, geo, language)
    return generate_caption_from_geo(geo, language)


def build_captions(route: dict) -> list[dict]:
    init_db()
    lang = route.get("lang", "bilingual")
    out = []
    prev_zh = prev_en = None
    for wp in route["waypoints"]:
        zh = en = ""
        # 固定文案优先：途经点提供 cap_zh/cap_en 时直接采用，跳过 AI，
        # 保证史实准确、中英一致、与画面对应。
        if lang in ("zh", "bilingual"):
            zh = wp.get("cap_zh") or caption_for_waypoint(wp, "zh")
        if lang in ("en", "bilingual"):
            en = wp.get("cap_en") or caption_for_waypoint(wp, "en")
        # 去重：与上一条完全相同则跳过该语言（极少见）
        if zh and zh == prev_zh:
            zh = ""
        if en and en == prev_en:
            en = ""
        prev_zh, prev_en = zh or prev_zh, en or prev_en
        out.append({
            "time": float(wp["time"]),
            "end": float(wp["time"]) + CAPTION_DURATION,
            "name": wp.get("name_zh") or wp.get("name_en"),
            "zh": zh,
            "en": en,
        })
    return out


def _ass_time(sec: float) -> str:
    h = int(sec // 3600); m = int((sec % 3600) // 60); s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def generate_bilingual_ass(caps: list[dict], path: str):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ZH,PingFang SC,34,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,0,2,40,40,84,1
Style: EN,PingFang SC,24,&H00DDDDDD,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,40,40,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(header)
        for c in caps:
            st, en_t = _ass_time(c["time"]), _ass_time(c["end"])
            if c["zh"]:
                f.write(f"Dialogue: 0,{st},{en_t},ZH,,0,0,0,,{{\\fad(300,300)}}{c['zh']}\n")
            if c["en"]:
                f.write(f"Dialogue: 0,{st},{en_t},EN,,0,0,0,,{{\\fad(300,300)}}{c['en']}\n")
    print(f"✅ 双语ASS: {path}")


def _srt_time(s: float) -> str:
    h = int(s // 3600); m = int((s % 3600) // 60); sec = int(s % 60); ms = int((s - int(s)) * 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def generate_srt(caps: list[dict], path: str):
    with open(path, "w", encoding="utf-8") as f:
        i = 1
        for c in caps:
            lines = [x for x in (c["zh"], c["en"]) if x]
            if not lines:
                continue
            f.write(f"{i}\n{_srt_time(c['time'])} --> {_srt_time(c['end'])}\n")
            f.write("\n".join(lines) + "\n\n")
            i += 1
    print(f"✅ SRT: {path}")


def burn(video: str, ass: str, out: str, encoder: str = "vt"):
    if encoder == "vt":
        venc = ["-c:v", "h264_videotoolbox", "-b:v", "40M"]
    else:
        venc = ["-c:v", "libx264", "-preset", "slow", "-crf", "18"]
    cmd = [
        "ffmpeg", "-i", video,
        "-vf", f"ass='{ass}'",
        *venc,
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-y", out,
    ]
    print(f"\n🎬 烧制中 (encoder={encoder})...\n   -> {out}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0:
        mb = Path(out).stat().st_size / 1024 / 1024
        print(f"✅ 完成: {mb:.1f} MB")
        return True
    print(f"❌ FFmpeg错误:\n{r.stderr[-1200:]}")
    return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("route_json")
    ap.add_argument("--burn", action="store_true")
    ap.add_argument("--encoder", choices=["vt", "x264"], default="vt")
    ap.add_argument("--out")
    ns = ap.parse_args(argv)

    route = json.loads(Path(ns.route_json).read_text(encoding="utf-8"))
    video = route["video"]
    dur = get_video_duration(video)
    # 丢弃超出视频时长的途经点
    route["waypoints"] = [w for w in route["waypoints"] if float(w["time"]) < dur - 1]

    caps = build_captions(route)
    print("\n=== 双语字幕预览 ===")
    for c in caps:
        m, s = divmod(int(c["time"]), 60)
        print(f"[{m:02d}:{s:02d}] {c['name']}")
        if c["zh"]:
            print(f"        ZH: {c['zh']}")
        if c["en"]:
            print(f"        EN: {c['en']}")

    out_dir = Path(ns.out) if ns.out else Path(video).parent / "captioned"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(video).stem
    ass_path = str(out_dir / f"{stem}.ass")
    generate_bilingual_ass(caps, ass_path)
    generate_srt(caps, str(out_dir / f"{stem}.srt"))
    (out_dir / f"{stem}_captions.json").write_text(
        json.dumps(caps, ensure_ascii=False, indent=2), encoding="utf-8")

    if ns.burn:
        burn(video, ass_path, str(out_dir / f"{stem}_captioned.mp4"), encoder=ns.encoder)
    else:
        print("\n(未烧制。确认文案后加 --burn 即可合成)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
