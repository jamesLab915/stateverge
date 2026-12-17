#!/usr/bin/env python3
"""
auto_caption.py
主流水线：iPhone驾驶视频 → GPS提取 → 地点识别 → OpenAI文案 → FFmpeg字幕叠加
用法: python auto_caption.py <视频文件> [--lang zh|en] [--output 输出路径]
系统依赖: brew install exiftool ffmpeg
"""

import subprocess
import json
import sys
import os
import argparse
import tempfile
from pathlib import Path
from datetime import datetime

from extract_gps import extract_gps
from location_knowledge import init_db, get_caption_for_location

# ─── 配置 ───────────────────────────────────────────
FONT_PATH = "/System/Library/Fonts/PingFang.ttc"   # macOS中文字体
FONT_SIZE = 36
CAPTION_DURATION = 5.0    # 每条字幕显示秒数
CAPTION_INTERVAL = 45.0   # 每隔多少秒触发一次字幕（避免太密）
OUTPUT_DIR = Path.home() / "Desktop" / "StateVerge_Output"
# ────────────────────────────────────────────────────


def generate_caption_timeline(gps_data: dict, language: str = "zh") -> list[dict]:
    """根据GPS数据生成字幕时间轴"""
    duration = gps_data.get("duration", 0)
    gps_points = gps_data.get("gps_points", [])

    if not gps_points:
        print("⚠️  无GPS数据，跳过字幕生成")
        return []

    captions = []

    base_lat = gps_points[0]["lat"]
    base_lng = gps_points[0]["lng"]

    trigger_times = [5.0]
    if duration > 60:
        trigger_times.append(duration * 0.35)
    if duration > 120:
        trigger_times.append(duration * 0.65)

    print(f"📝 生成 {len(trigger_times)} 条字幕...")

    for i, ts in enumerate(trigger_times):
        if ts >= duration - CAPTION_DURATION:
            continue

        print(f"   [{i+1}/{len(trigger_times)}] 时间点 {ts:.0f}s...")
        result = get_caption_for_location(base_lat, base_lng, language)

        if result["caption"]:
            captions.append({
                "timestamp": ts,
                "end_time": ts + CAPTION_DURATION,
                "caption": result["caption"],
                "location_name": result["location_name"],
                "source": result["source"],
            })
            print(f"   ✅ {result['location_name']}: {result['caption']}")

    return captions


def generate_srt(captions: list[dict], output_path: str):
    """生成SRT字幕文件"""
    def seconds_to_srt_time(s: float) -> str:
        h = int(s // 3600)
        m = int((s % 3600) // 60)
        sec = int(s % 60)
        ms = int((s - int(s)) * 1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"

    with open(output_path, "w", encoding="utf-8") as f:
        for i, cap in enumerate(captions, 1):
            f.write(f"{i}\n")
            f.write(f"{seconds_to_srt_time(cap['timestamp'])} --> {seconds_to_srt_time(cap['end_time'])}\n")
            f.write(f"{cap['caption']}\n\n")

    print(f"✅ SRT字幕: {output_path}")


def generate_ass(captions: list[dict], output_path: str, style: str = "netflix"):
    """生成ASS字幕文件（支持高级样式）"""

    styles = {
        "netflix": {"fontname": "PingFang SC", "fontsize": 32, "primary_color": "&H00FFFFFF", "outline_color": "&H00000000", "outline": 2, "shadow": 0, "bold": 0, "alignment": 2, "margin_v": 60},
        "minimal": {"fontname": "PingFang SC", "fontsize": 28, "primary_color": "&H00E8E8E8", "outline_color": "&H80000000", "outline": 1, "shadow": 0, "bold": 0, "alignment": 2, "margin_v": 80},
        "card": {"fontname": "PingFang SC", "fontsize": 30, "primary_color": "&H00FFFFFF", "outline_color": "&H00000000", "outline": 0, "shadow": 0, "bold": 0, "alignment": 7, "margin_v": 40},
    }

    s = styles.get(style, styles["netflix"])

    def seconds_to_ass_time(sec: float) -> str:
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        ss = sec % 60
        return f"{h}:{m:02d}:{ss:05.2f}"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
Timer: 100.0000

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{s['fontname']},{s['fontsize']},{s['primary_color']},&H000000FF,{s['outline_color']},&H80000000,{s['bold']},0,0,0,100,100,0,0,1,{s['outline']},{s['shadow']},{s['alignment']},30,30,{s['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header)
        for cap in captions:
            text = f"{{\\fad(300,300)}}{cap['caption']}"
            f.write(f"Dialogue: 0,{seconds_to_ass_time(cap['timestamp'])},{seconds_to_ass_time(cap['end_time'])},Default,,0,0,0,,{text}\n")

    print(f"✅ ASS字幕: {output_path}")


def burn_subtitles_ffmpeg(video_path: str, subtitle_path: str, output_path: str,
                          enhance: bool = True):
    """FFmpeg合成：字幕叠加 + 可选画质增强"""

    vf_filters = []

    if enhance:
        vf_filters += [
            "unsharp=5:5:0.8:3:3:0.0",
            "eq=contrast=1.05:brightness=0.02:saturation=0.9",
        ]

    sub_ext = Path(subtitle_path).suffix.lower()
    if sub_ext == ".ass":
        vf_filters.append(f"ass='{subtitle_path}'")
    else:
        vf_filters.append(f"subtitles='{subtitle_path}':force_style='FontName=PingFang SC,FontSize=32,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,MarginV=60'")

    vf_string = ",".join(vf_filters)

    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vf", vf_string,
        "-c:v", "libx264",
        "-preset", "slow",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-y",
        output_path,
    ]

    print("\n🎬 FFmpeg合成中...")
    print(f"   输入: {Path(video_path).name}")
    print(f"   输出: {Path(output_path).name}")

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        size_mb = Path(output_path).stat().st_size / 1024 / 1024
        print(f"✅ 合成完成: {size_mb:.1f} MB")
        return True
    else:
        print(f"❌ FFmpeg错误:\n{result.stderr[-1000:]}")
        return False


def save_caption_report(captions: list[dict], video_path: str, output_dir: Path):
    """保存字幕报告JSON"""
    report = {
        "video": str(video_path),
        "generated_at": datetime.now().isoformat(),
        "caption_count": len(captions),
        "captions": captions,
    }

    report_path = output_dir / f"{Path(video_path).stem}_captions.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"✅ 报告: {report_path}")


# ══════════════════════════════════════════════════
# 主入口
# ══════════════════════════════════════════════════

def process_video(video_path: str, language: str = "zh",
                  subtitle_style: str = "netflix",
                  enhance: bool = True,
                  output_dir: str = None):
    """处理单个视频"""

    video_path = Path(video_path)
    if not video_path.exists():
        print(f"❌ 文件不存在: {video_path}")
        return False

    out_dir = Path(output_dir) if output_dir else OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*50}")
    print(f"🎥 处理: {video_path.name}")
    print(f"{'='*50}")

    gps_data = extract_gps(str(video_path))

    captions = generate_caption_timeline(gps_data, language)

    if not captions:
        print("⚠️  无字幕生成，跳过此视频")
        return False

    with tempfile.TemporaryDirectory() as tmp:
        ass_path = os.path.join(tmp, "captions.ass")
        srt_path = str(out_dir / f"{video_path.stem}_captions.srt")

        generate_ass(captions, ass_path, style=subtitle_style)
        generate_srt(captions, srt_path)

        output_path = str(out_dir / f"{video_path.stem}_captioned.mp4")
        success = burn_subtitles_ffmpeg(
            str(video_path), ass_path, output_path, enhance=enhance
        )

    if success:
        save_caption_report(captions, str(video_path), out_dir)
        print(f"\n🎉 完成！输出: {output_path}")

    return success


def batch_process(folder: str, language: str = "zh", **kwargs):
    """批量处理文件夹中的所有视频"""
    folder = Path(folder)
    videos = list(folder.glob("*.MOV")) + list(folder.glob("*.mp4")) + list(folder.glob("*.mov"))

    print(f"\n📂 找到 {len(videos)} 个视频文件")

    results = {"success": 0, "failed": 0}

    for i, video in enumerate(videos, 1):
        print(f"\n[{i}/{len(videos)}]")
        success = process_video(str(video), language=language, **kwargs)
        if success:
            results["success"] += 1
        else:
            results["failed"] += 1

    print(f"\n{'='*50}")
    print(f"批量处理完成: ✅ {results['success']} 成功 / ❌ {results['failed']} 失败")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="iPhone驾驶视频自动字幕工具")
    parser.add_argument("input", nargs="?", help="视频文件或文件夹路径")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="字幕语言")
    parser.add_argument("--style", choices=["netflix", "minimal", "card"],
                        default="netflix", help="字幕样式")
    parser.add_argument("--output", help="输出目录")
    parser.add_argument("--no-enhance", action="store_true", help="跳过画质增强")
    parser.add_argument("--batch", action="store_true", help="批量处理文件夹")
    parser.add_argument("--init-db", action="store_true", help="初始化/重置知识库")

    args = parser.parse_args()

    init_db()

    if args.init_db:
        print("知识库已初始化")
        sys.exit(0)

    if not args.input:
        parser.error("需要提供视频文件或文件夹路径（或用 --init-db）")

    if args.batch:
        batch_process(
            args.input,
            language=args.lang,
            subtitle_style=args.style,
            enhance=not args.no_enhance,
            output_dir=args.output,
        )
    else:
        process_video(
            args.input,
            language=args.lang,
            subtitle_style=args.style,
            enhance=not args.no_enhance,
            output_dir=args.output,
        )
