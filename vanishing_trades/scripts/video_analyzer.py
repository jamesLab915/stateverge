"""
video_analyzer.py

公域历史视频素材批量内容识别脚本
- 有字幕 SRT → 直接读取
- 无字幕 → FFmpeg 提取音频 → Whisper 转录
- GPT-4o-mini → 内容摘要 + 分类 + 频道匹配
- 输出 CSV + JSON 报告

依赖：
    pip install openai-whisper openai tqdm
    brew install ffmpeg   # 已有则跳过

用法：
    python video_analyzer.py --input /path/to/videos
    python video_analyzer.py --input /path/to/videos --output report.csv
    python video_analyzer.py --input /path/to/videos --whisper-model large-v3
    python video_analyzer.py --input /path/to/videos --skip-gpt  # 只转录不分类
"""

import argparse
import csv
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime

log = logging.getLogger("analyzer")

# ── Config ────────────────────────────────────────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "large-v3")  # tiny/base/small/medium/large-v3
GPT_MODEL = "gpt-4o-mini"
MAX_TRANSCRIPT = 3000  # chars fed to GPT (cost control)
AUDIO_SAMPLE_HZ = 16000  # Whisper requirement

# StateVerge 频道列表供 GPT 参考
CHANNELS = [
    "StateVerge NYC       — NYC 驾驶/城市影像",
    "StateVerge Light     — 英文信仰/励志音乐",
    "StateVerge Music ZH  — 中文音乐",
    "消失的行业           — 20世纪消失职业纪录片",
    "历史案件             — 20世纪重大案件解说",
    "公共领域古典音乐     — 纯音乐频道",
    "不适合 / 需人工判断",
]

# CSV 输出字段
CSV_FIELDS = [
    "file",
    "duration_sec",
    "has_srt",
    "language",
    "transcript_preview",
    "summary",
    "era",
    "location",
    "people",
    "topics",
    "channel_match",
    "quality_score",
    "quality_reason",
    "srt_path",
    "processed_at",
    "error",
]


# ── FFmpeg helpers ────────────────────────────────────────────────────────────


def get_duration(video_path: Path) -> float:
    """Return video duration in seconds via ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return float(result.stdout.strip() or 0)
    except Exception:
        return 0.0


def extract_audio(video_path: Path, out_wav: Path) -> bool:
    """Extract mono 16kHz WAV from video for Whisper."""
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                str(AUDIO_SAMPLE_HZ),
                "-f",
                "wav",
                str(out_wav),
            ],
            capture_output=True,
            timeout=300,
        )
        return result.returncode == 0 and out_wav.exists()
    except Exception as e:
        log.error("Audio extract failed: %s", e)
        return False


# ── SRT helpers ───────────────────────────────────────────────────────────────


def find_srt(video_path: Path) -> Path | None:
    """
    Look for an SRT file next to the video.
    Tries: same name, same name with .zh/.en suffix, any .srt in same dir.
    """
    stem = video_path.stem
    parent = video_path.parent

    candidates = [
        parent / f"{stem}.srt",
        parent / f"{stem}.zh.srt",
        parent / f"{stem}.en.srt",
        parent / f"{stem}.chs.srt",
        parent / f"{stem}.cht.srt",
    ]
    for c in candidates:
        if c.exists():
            return c

    for srt in parent.glob("*.srt"):
        if stem.lower() in srt.stem.lower() or srt.stem.lower() in stem.lower():
            return srt

    return None


def parse_srt(srt_path: Path) -> str:
    """Extract plain text from SRT file, strip timecodes."""
    lines = srt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    text_lines = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.isdigit():
            continue
        if "-->" in line:
            continue
        text_lines.append(line)
    return " ".join(text_lines)


# ── Whisper transcription ─────────────────────────────────────────────────────

_whisper_model = None


def _load_whisper(model_name: str):
    global _whisper_model
    if _whisper_model is None:
        try:
            import whisper
        except ImportError:
            raise RuntimeError(
                "whisper not installed.\n"
                "Run: pip install openai-whisper"
            )
        log.info("Loading Whisper model: %s (first load may take a minute)…", model_name)
        _whisper_model = whisper.load_model(model_name)
        log.info("Whisper ready.")
    return _whisper_model


def transcribe_audio(wav_path: Path, model_name: str) -> dict:
    """Transcribe WAV with Whisper. Returns {"text": str, "language": str}"""
    model = _load_whisper(model_name)
    result = model.transcribe(
        str(wav_path),
        task="transcribe",
        fp16=False,
        language=None,
    )
    return {
        "text": result.get("text", "").strip(),
        "language": result.get("language", "unknown"),
    }


# ── GPT classification ────────────────────────────────────────────────────────

SYSTEM_CLASSIFY = """你是一位专注于公共领域历史影像素材的内容分析师。
分析给定的视频转录文字，提取关键信息，用于 YouTube 频道素材管理。
只输出 JSON，不要任何前言。"""

USER_CLASSIFY = """请分析以下历史视频的转录内容：

文件名：{filename}
时长：{duration}秒
转录文字：
{transcript}

请输出以下 JSON 结构：
{{
  "summary": "内容摘要（2-3句，中文）",
  "era": "年代（如 1920s、1940-1950、二战时期）",
  "location": "地点（如 纽约、德国、不明）",
  "people": "涉及人物或职业（如 工人、政治人物、平民）",
  "topics": ["主题标签1", "主题标签2", "主题标签3"],
  "language": "视频语言（zh/en/de/fr/silent/other）",
  "channel_match": "最适合的频道名称（从以下选一个）",
  "quality_score": 评分1-10（10=内容清晰完整，1=噪音/无内容）,
  "quality_reason": "评分理由（一句话）"
}}

可选频道：
{channels}

只输出 JSON。"""


def classify_with_gpt(filename: str, duration: float, transcript: str) -> dict:
    """Send transcript to GPT-4o-mini for classification."""
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("openai not installed: pip install openai")

    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not set")

    client = OpenAI(api_key=OPENAI_API_KEY)

    trimmed = transcript[:MAX_TRANSCRIPT]
    if len(transcript) > MAX_TRANSCRIPT:
        trimmed += "\n...(截断)"

    prompt = USER_CLASSIFY.format(
        filename=filename,
        duration=int(duration),
        transcript=trimmed,
        channels="\n".join(f"  - {ch}" for ch in CHANNELS),
    )

    resp = client.chat.completions.create(
        model=GPT_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_CLASSIFY},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
        max_tokens=600,
    )

    raw = resp.choices[0].message.content
    return json.loads(raw)


# ── Per-file processing ───────────────────────────────────────────────────────


def process_video(
    video_path: Path,
    whisper_model: str,
    skip_gpt: bool = False,
) -> dict:
    """Full pipeline for one video file. Returns a result dict matching CSV_FIELDS."""
    result = {f: "" for f in CSV_FIELDS}
    result["file"] = video_path.name
    result["processed_at"] = datetime.now().isoformat(timespec="seconds")

    try:
        duration = get_duration(video_path)
        result["duration_sec"] = round(duration, 1)

        srt_path = find_srt(video_path)
        if srt_path:
            log.info("  Using SRT: %s", srt_path.name)
            transcript = parse_srt(srt_path)
            language = "auto-srt"
            result["has_srt"] = "yes"
            result["srt_path"] = str(srt_path)
        else:
            log.info("  No SRT found — running Whisper…")
            result["has_srt"] = "no"

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                wav_path = Path(tmp.name)

            try:
                ok = extract_audio(video_path, wav_path)
                if not ok:
                    raise RuntimeError("FFmpeg audio extraction failed")

                whisper_result = transcribe_audio(wav_path, whisper_model)
                transcript = whisper_result["text"]
                language = whisper_result["language"]
            finally:
                wav_path.unlink(missing_ok=True)

        result["language"] = language
        result["transcript_preview"] = transcript[:300].replace("\n", " ")

        if not transcript.strip():
            result["quality_score"] = 1
            result["quality_reason"] = "无法提取文字内容"
            log.warning("  Empty transcript for %s", video_path.name)
            return result

        if skip_gpt:
            log.info("  GPT skipped (--skip-gpt)")
            return result

        if not OPENAI_API_KEY:
            log.warning("  OPENAI_API_KEY not set — skipping GPT classification")
            return result

        log.info("  Classifying with GPT…")
        gpt = classify_with_gpt(video_path.name, duration, transcript)

        result["summary"] = gpt.get("summary", "")
        result["era"] = gpt.get("era", "")
        result["location"] = gpt.get("location", "")
        result["people"] = gpt.get("people", "")
        result["topics"] = ", ".join(gpt.get("topics", []))
        result["channel_match"] = gpt.get("channel_match", "")
        result["quality_score"] = gpt.get("quality_score", "")
        result["quality_reason"] = gpt.get("quality_reason", "")
        if not result["language"] or result["language"] == "auto-srt":
            result["language"] = gpt.get("language", result["language"])

    except Exception as e:
        log.error("  ERROR processing %s: %s", video_path.name, e)
        result["error"] = str(e)[:300]

    return result


# ── Batch runner ──────────────────────────────────────────────────────────────


def write_json_report(csv_path: Path, json_path: Path) -> None:
    """Export CSV rows to JSON for downstream tooling."""
    if not csv_path.exists():
        return
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_csv": str(csv_path),
        "total": len(rows),
        "items": rows,
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("JSON report: %s", json_path)


def run_batch(
    input_dir: Path,
    output_csv: Path,
    whisper_model: str,
    skip_gpt: bool = False,
    resume: bool = True,
    limit: int = 0,
    json_path: Path | None = None,
) -> None:
    """Process all MP4 files in input_dir."""
    videos = sorted(input_dir.rglob("*.mp4"))
    if not videos:
        log.error("No MP4 files found in: %s", input_dir)
        return

    log.info("Found %d MP4 files", len(videos))

    done_files = set()
    if resume and output_csv.exists():
        with output_csv.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("error", "").strip() == "":
                    done_files.add(row["file"])
        log.info("Resume: %d already processed, skipping", len(done_files))

    pending = [v for v in videos if v.name not in done_files]
    if limit:
        pending = pending[:limit]

    log.info("Processing %d files…", len(pending))

    write_header = not output_csv.exists()
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    try:
        from tqdm import tqdm

        iterator = tqdm(pending, unit="video")
    except ImportError:
        iterator = pending

    with output_csv.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        if write_header:
            writer.writeheader()

        for video_path in iterator:
            log.info("[%s]", video_path.name)
            result = process_video(video_path, whisper_model, skip_gpt)
            writer.writerow(result)
            f.flush()

    log.info("Done. Report: %s", output_csv)
    out_json = json_path or output_csv.with_suffix(".json")
    write_json_report(output_csv, out_json)
    _print_summary(output_csv)


def _print_summary(csv_path: Path):
    """Print a quick summary of results."""
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        return

    total = len(rows)
    errors = sum(1 for r in rows if r.get("error"))
    has_srt = sum(1 for r in rows if r.get("has_srt") == "yes")

    channels: dict[str, int] = {}
    for r in rows:
        ch = r.get("channel_match", "未分类") or "未分类"
        channels[ch] = channels.get(ch, 0) + 1

    print(f"\n{'=' * 50}")
    print(f"总计：{total} 个文件")
    print(f"有字幕：{has_srt}  无字幕（Whisper）：{total - has_srt}")
    print(f"处理错误：{errors}")
    print("\n频道分布：")
    for ch, count in sorted(channels.items(), key=lambda x: -x[1]):
        print(f"  {count:>4}  {ch}")
    print(f"\n报告文件：{csv_path}")


# ── CLI ───────────────────────────────────────────────────────────────────────


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    parser = argparse.ArgumentParser(
        description="公域历史视频素材批量内容识别",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 基础用法（Whisper large-v3 + GPT分类）
  python video_analyzer.py --input ~/历史素材

  # 只转录，不用GPT（省钱）
  python video_analyzer.py --input ~/历史素材 --skip-gpt

  # 用较小的 Whisper 模型（更快，精度稍低）
  python video_analyzer.py --input ~/历史素材 --whisper-model medium

  # 限制处理数量（先试试）
  python video_analyzer.py --input ~/历史素材 --limit 5

  # 指定输出文件
  python video_analyzer.py --input ~/历史素材 --output ~/Desktop/素材报告.csv
""",
    )

    parser.add_argument(
        "--input",
        required=True,
        metavar="DIR",
        help="MP4 视频目录（递归扫描）",
    )
    parser.add_argument(
        "--output",
        default="video_analysis.csv",
        metavar="CSV",
        help="输出 CSV 文件路径（默认 video_analysis.csv）",
    )
    parser.add_argument(
        "--json",
        default="",
        metavar="JSON",
        help="JSON 报告路径（默认与 CSV 同名 .json）",
    )
    parser.add_argument(
        "--whisper-model",
        default=WHISPER_MODEL,
        choices=["tiny", "base", "small", "medium", "large-v3"],
        help=f"Whisper 模型大小（默认 {WHISPER_MODEL}）",
    )
    parser.add_argument(
        "--skip-gpt",
        action="store_true",
        help="跳过 GPT 分类，只做转录",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="不续跑，重新处理所有文件",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        metavar="N",
        help="最多处理 N 个文件（测试用）",
    )

    args = parser.parse_args()

    input_dir = Path(args.input).expanduser()
    output_csv = Path(args.output).expanduser()
    json_path = Path(args.json).expanduser() if args.json else None

    if not input_dir.exists():
        print(f"错误：目录不存在：{input_dir}")
        sys.exit(1)

    run_batch(
        input_dir=input_dir,
        output_csv=output_csv,
        whisper_model=args.whisper_model,
        skip_gpt=args.skip_gpt,
        resume=not args.no_resume,
        limit=args.limit,
        json_path=json_path,
    )


if __name__ == "__main__":
    main()
