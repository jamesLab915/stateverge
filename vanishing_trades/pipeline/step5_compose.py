"""Step 5 —— FFmpeg 视频合成 + 字幕。

把素材、旁白、字幕合成为最终成片：
  1. 拼接旁白音轨（段落间留短停顿），同时算出每段的字幕时间轴
  2. 拼接修复后的画面，循环/裁剪到与旁白等长
  3. 生成 SRT 字幕
  4. 烧录字幕并混流，输出 data/output/<trade>_<lang>.mp4
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from config import settings
from pipeline import ffmpeg
from pipeline.log import get_logger

log = get_logger("step5_compose")

# 段落间停顿（秒）
GAP = 0.4


def _fmt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _make_silence(path: Path, duration: float) -> None:
    ffmpeg.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=44100",
            "-t", f"{duration}", str(path),
        ]
    )


def _build_audio_and_srt(manifest: dict, work: Path) -> tuple[Path, Path, float]:
    segments = manifest["segments"]
    silence = work / "silence.wav"
    _make_silence(silence, GAP)

    # 拼接列表 + 字幕时间轴
    concat_list = work / "audio_list.txt"
    srt_lines = []
    cursor = 0.0
    lines = []
    for i, seg in enumerate(segments):
        start = cursor
        end = cursor + seg["duration"]
        srt_lines.append(
            f"{i + 1}\n{_fmt_ts(start)} --> {_fmt_ts(end)}\n{seg['text']}\n"
        )
        lines.append(f"file '{Path(seg['audio']).resolve()}'")
        cursor = end
        if i < len(segments) - 1:
            lines.append(f"file '{silence.resolve()}'")
            cursor += GAP

    concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

    narration = work / "narration.wav"
    ffmpeg.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list), "-c", "copy", str(narration),
        ]
    )

    srt = work / "subs.srt"
    srt.write_text("\n".join(srt_lines), encoding="utf-8")
    return narration, srt, cursor


def _build_visual(clips: list[Path], duration: float, work: Path) -> Path:
    """拼接所有画面并循环/裁剪到 duration 秒。"""
    concat_list = work / "video_list.txt"
    concat_list.write_text(
        "\n".join(f"file '{c.resolve()}'" for c in clips) + "\n", encoding="utf-8"
    )

    joined = work / "joined.mp4"
    ffmpeg.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list), "-c", "copy", str(joined),
        ]
    )

    looped = work / "visual.mp4"
    ffmpeg.run(
        [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(joined),
            "-t", f"{duration}",
            *ffmpeg.video_encode_args(),
            "-pix_fmt", "yuv420p", "-an", str(looped),
        ]
    )
    return looped


def run(
    trade: str,
    lang: str,
    clips: list[Path],
    tts_manifest: str | Path,
    force: bool = False,
) -> Path:
    """合成成片，返回最终 mp4 路径。"""
    out_path = settings.output_path_for(trade, lang)
    if out_path.exists() and not force:
        log.info("成片已存在：%s", out_path)
        return out_path

    if not clips:
        raise RuntimeError("没有可用画面素材，无法合成。")

    manifest = json.loads(Path(tts_manifest).read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory(prefix="vt_compose_") as tmp:
        work = Path(tmp)
        log.info("拼接旁白与字幕…")
        narration, srt, total = _build_audio_and_srt(manifest, work)

        log.info("准备画面（目标 %.1f 秒）…", total)
        visual = _build_visual(clips, total, work)

        log.info("烧录字幕并混流 -> %s", out_path.name)
        # subtitles 过滤器需要转义路径里的特殊字符
        srt_escaped = str(srt).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        # 34pt 加粗白字 + 半透明黑底框，1080p 全屏清晰可读
        style = (
            "FontName=PingFang SC,Bold=1,FontSize=34,PrimaryColour=&H00FFFFFF,"
            "BackColour=&H99000000,BorderStyle=3,Outline=0,Shadow=1,"
            "Alignment=2,MarginV=60"
        )
        # 纪录片色调：微提对比+降饱和+暗角；送出 -14 LUFS 符合 YouTube 响度标准
        vf_chain = (
            f"eq=contrast=1.06:brightness=0.02:saturation=0.88,"
            f"vignette=PI/4,"
            f"subtitles='{srt_escaped}':force_style='{style}'"
        )
        ffmpeg.run(
            [
                "ffmpeg", "-y",
                "-i", str(visual),
                "-i", str(narration),
                "-vf", vf_chain,
                "-map", "0:v:0", "-map", "1:a:0",
                *ffmpeg.video_encode_args(),
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-shortest", str(out_path),
            ]
        )

    log.info("成片完成：%s", out_path)

    # 同步到 episode 目录 final.mp4（供 visual_polish / quality_gate 使用）
    final_path = settings.final_video_path_for(trade, lang)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    if final_path.resolve() != out_path.resolve():
        shutil.copy2(out_path, final_path)
        log.info("已同步 episode 成片：%s", final_path)

    return out_path
