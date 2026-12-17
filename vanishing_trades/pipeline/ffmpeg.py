"""FFmpeg / FFprobe 薄封装。"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from config.settings import VIDEO_BITRATE, VIDEO_FPS
from pipeline.log import get_logger

log = get_logger("ffmpeg")


def require(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        raise RuntimeError(f"找不到可执行文件 `{binary}`，请确认已安装并在 PATH 中。")
    return path


def run(cmd: list[str], *, quiet: bool = True) -> subprocess.CompletedProcess:
    log.debug("$ %s", " ".join(cmd))
    return subprocess.run(
        cmd,
        check=True,
        capture_output=quiet,
        text=True,
    )


def video_encode_args() -> list[str]:
    """H.264 编码参数（共享层）。

    读取 config.settings 模块级 VIDEO_BITRATE，供 step2 / step5 / step8 统一使用。
    HQ 模式（VIDEO_BITRATE 为空）: CRF 18 + tune film，质量优先。
    标准模式: 固定码率 + maxrate 上限 + bufsize 2x，防码率溢出。
    """
    if VIDEO_BITRATE:
        # 解析数字部分，生成 bufsize（2x bitrate）
        raw = VIDEO_BITRATE.upper().rstrip("MK")
        unit = "M" if VIDEO_BITRATE.upper().endswith("M") else "K"
        try:
            bufsize = f"{int(raw) * 2}{unit}"
        except ValueError:
            bufsize = VIDEO_BITRATE
        return [
            "-c:v", "libx264", "-preset", "slow",
            "-b:v", VIDEO_BITRATE, "-maxrate", VIDEO_BITRATE, "-bufsize", bufsize,
            "-tune", "film",
        ]
    return ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-tune", "film"]


def video_fps_args() -> list[str]:
    """目标帧率（读取模块级 VIDEO_FPS）。"""
    return ["-r", str(VIDEO_FPS)]


def probe_duration(path: str | Path) -> float:
    """返回媒体时长（秒）。"""
    info = probe_media(path)
    return float(info.get("duration") or 0.0)


def probe_media(path: str | Path) -> dict:
    """ffprobe 解析视频/音频流与容器信息。"""
    require("ffprobe")
    path = Path(path)
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,bit_rate:stream=index,codec_type,width,height,"
            "r_frame_rate,avg_frame_rate,duration,codec_name",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(out.stdout or "{}")
    fmt = data.get("format") or {}
    streams = data.get("streams") or []

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    def _fps(stream: dict | None) -> float | None:
        if not stream:
            return None
        rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or ""
        if not rate or rate == "0/0":
            return None
        if "/" in rate:
            num, den = rate.split("/", 1)
            try:
                return float(num) / float(den)
            except (ValueError, ZeroDivisionError):
                return None
        try:
            return float(rate)
        except ValueError:
            return None

    duration = 0.0
    try:
        duration = float(fmt.get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0

    size_bytes = 0
    try:
        size_bytes = int(fmt.get("size") or 0)
    except (TypeError, ValueError):
        size_bytes = 0

    return {
        "path": str(path),
        "exists": path.exists(),
        "duration": duration,
        "video_duration": float(video_stream.get("duration") or duration) if video_stream else 0.0,
        "audio_duration": float(audio_stream.get("duration") or duration) if audio_stream else 0.0,
        "width": int(video_stream.get("width") or 0) if video_stream else 0,
        "height": int(video_stream.get("height") or 0) if video_stream else 0,
        "fps": _fps(video_stream),
        "file_size_bytes": size_bytes,
        "file_size_mb": round(size_bytes / (1024 * 1024), 2) if size_bytes else 0.0,
        "has_video": video_stream is not None,
        "has_audio": audio_stream is not None,
        "video_codec": video_stream.get("codec_name") if video_stream else None,
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
    }


def detect_black_frames(path: str | Path, sample_duration: float = 120.0) -> dict:
    """检测黑场比例（采样前 sample_duration 秒或全片）。"""
    require("ffmpeg")
    path = Path(path)
    media = probe_media(path)
    dur = min(media.get("duration") or 0.0, sample_duration) or sample_duration
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-t",
        str(dur),
        "-i",
        str(path),
        "-vf",
        "blackdetect=d=0.12:pix_th=0.10",
        "-an",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    black_total = 0.0
    for line in stderr.splitlines():
        if "black_duration:" in line:
            try:
                part = line.split("black_duration:", 1)[1].split()[0]
                black_total += float(part)
            except (IndexError, ValueError):
                continue
    ratio = black_total / dur if dur > 0 else 0.0
    return {
        "sample_duration": dur,
        "black_duration": round(black_total, 3),
        "black_ratio": round(ratio, 4),
        "high_black_ratio": ratio > 0.35,
    }


def detect_silence(path: str | Path, noise_db: float = -50.0) -> dict:
    """检测静音段与平均音量（volumedetect + silencedetect）。"""
    require("ffmpeg")
    path = Path(path)
    media = probe_media(path)
    dur = media.get("duration") or 0.0

    vol_cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    vol_proc = subprocess.run(vol_cmd, capture_output=True, text=True)
    vol_text = vol_proc.stderr or ""
    mean_volume = None
    max_volume = None
    for line in vol_text.splitlines():
        if "mean_volume:" in line:
            try:
                mean_volume = float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except (IndexError, ValueError):
                pass
        if "max_volume:" in line:
            try:
                max_volume = float(line.split("max_volume:")[1].split("dB")[0].strip())
            except (IndexError, ValueError):
                pass

    silence_cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d=0.5",
        "-f",
        "null",
        "-",
    ]
    sil_proc = subprocess.run(silence_cmd, capture_output=True, text=True)
    sil_text = sil_proc.stderr or ""
    silence_duration = 0.0
    for line in sil_text.splitlines():
        if "silence_duration:" in line:
            try:
                silence_duration += float(line.split("silence_duration:", 1)[1].strip())
            except (IndexError, ValueError):
                continue
    silence_ratio = silence_duration / dur if dur > 0 else 0.0
    mostly_silent = mean_volume is not None and mean_volume < noise_db
    return {
        "mean_volume_db": mean_volume,
        "max_volume_db": max_volume,
        "silence_duration": round(silence_duration, 3),
        "silence_ratio": round(silence_ratio, 4),
        "mostly_silent": mostly_silent,
    }
