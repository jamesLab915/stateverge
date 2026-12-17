"""Step 2 —— Real-ESRGAN + FFmpeg 画质修复。

对每个原始素材：
  1. FFmpeg 抽帧（按目标 fps）+ 轻度去噪
  2. realesrgan-ncnn-vulkan 逐帧超分
  3. FFmpeg 把放大后的帧重新编码为干净视频

如果 --skip-upscale，则只做归一化转码（统一分辨率/帧率/编码），
不调用 Real-ESRGAN。
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from config import settings
from pipeline import ffmpeg
from pipeline.log import get_logger

log = get_logger("step2_upscale")


def _clip_duration(path: Path) -> float:
    try:
        return ffmpeg.probe_duration(path)
    except Exception:
        return float(path.stat().st_size)


def _select_clips_for_upscale(clips: list[Path]) -> list[Path]:
    """UPSCALE_MAX_CLIPS>0 时只超分最短若干条（4x 全库不现实）。"""
    max_n = int(os.environ.get("UPSCALE_MAX_CLIPS", "0") or "0")
    if max_n <= 0 or len(clips) <= max_n:
        return clips
    ranked = sorted(clips, key=_clip_duration)
    picked = ranked[:max_n]
    log.info(
        "UPSCALE_MAX_CLIPS=%d：仅超分最短 %d 条（跳过 %d 条长片）",
        max_n, len(picked), len(clips) - len(picked),
    )
    for p in picked:
        log.info("  → %s (%.0fs)", p.name, _clip_duration(p))
    return picked


def _normalize_only(src: Path, dst: Path) -> None:
    """不超分，仅统一规格（用于 --skip-upscale）。"""
    ffmpeg.require("ffmpeg")
    vf = (
        f"scale={settings.video_width}:{settings.video_height}:"
        f"force_original_aspect_ratio=decrease,"
        f"pad={settings.video_width}:{settings.video_height}:(ow-iw)/2:(oh-ih)/2,"
        f"fps={settings.video_fps}"
    )
    ffmpeg.run(
        [
            "ffmpeg", "-y", "-i", str(src),
            "-vf", vf,
            *ffmpeg.video_encode_args(),
            "-pix_fmt", "yuv420p", "-an",
            str(dst),
        ]
    )


def _upscale_one(src: Path, dst: Path) -> None:
    """抽帧 -> Real-ESRGAN 超分 -> 重新编码。"""
    ffmpeg.require("ffmpeg")
    bin_path = shutil.which(settings.realesrgan_bin)
    if not bin_path:
        raise RuntimeError(
            f"找不到 `{settings.realesrgan_bin}`。请下载 Real-ESRGAN 二进制并加入 PATH，"
            "或使用 --skip-upscale。"
        )

    with tempfile.TemporaryDirectory(prefix="vt_frames_") as tmp:
        frames_in = Path(tmp) / "in"
        frames_out = Path(tmp) / "out"
        frames_in.mkdir()
        frames_out.mkdir()

        # 1) 抽帧 + 轻度去噪
        ffmpeg.run(
            [
                "ffmpeg", "-y", "-i", str(src),
                "-vf", f"fps={settings.video_fps},hqdn3d=2:1:2:3",
                str(frames_in / "frame_%06d.png"),
            ]
        )

        # 2) Real-ESRGAN 逐帧超分（目录批处理模式）
        #    必须显式 -m 指向模型目录，否则二进制找不到模型会直接 SIGSEGV。
        cmd = [
            bin_path,
            "-i", str(frames_in),
            "-o", str(frames_out),
            "-n", settings.realesrgan_model,
            "-s", str(settings.upscale_factor),
            "-f", "png",
        ]
        models_dir = Path(bin_path).resolve().parent / "models"
        if models_dir.is_dir():
            cmd += ["-m", str(models_dir)]
        ffmpeg.run(cmd, quiet=False)

        # 3) 放大后的帧 -> 目标分辨率/帧率，重新编码
        vf = (
            f"scale={settings.video_width}:{settings.video_height}:"
            f"force_original_aspect_ratio=decrease,"
            f"pad={settings.video_width}:{settings.video_height}:(ow-iw)/2:(oh-ih)/2"
        )
        ffmpeg.run(
            [
                "ffmpeg", "-y",
                "-framerate", str(settings.video_fps),
                "-i", str(frames_out / "frame_%06d.png"),
                "-vf", vf,
                *ffmpeg.video_encode_args(),
                "-pix_fmt", "yuv420p",
                str(dst),
            ]
        )


def run(
    trade: str,
    raw_clips: list[Path],
    skip_upscale: bool = False,
    force: bool = False,
) -> list[Path]:
    """处理所有素材，返回修复后的视频路径列表。"""
    out_dir = settings.processed_dir_for(trade) / "upscaled"
    out_dir.mkdir(parents=True, exist_ok=True)

    to_process = [] if skip_upscale else _select_clips_for_upscale(raw_clips)
    clip_index = {p.resolve(): i for i, p in enumerate(raw_clips)}

    if force and out_dir.exists():
        for old in out_dir.glob("clip_*.mp4"):
            old.unlink()

    results: list[Path] = []
    for clip in raw_clips:
        idx = clip_index[clip.resolve()]
        dst = out_dir / f"clip_{idx:03d}.mp4"
        if skip_upscale or clip not in to_process:
            if dst.exists() and not force:
                log.info("已存在 %s，跳过（%s）", dst.name, "跳过超分" if skip_upscale else "未入选 4x")
                results.append(dst)
                continue
            label = "归一化（跳过超分）" if skip_upscale else "归一化（未入选 4x）"
            log.info("[%d/%d] %s：%s", idx + 1, len(raw_clips), label, clip.name)
            if not dst.exists() or force:
                _normalize_only(clip, dst)
            results.append(dst)
            continue

        if dst.exists() and not force:
            log.info("已存在 %s，跳过", dst.name)
            results.append(dst)
            continue

        log.info("[%d/%d] 超分修复：%s", idx + 1, len(raw_clips), clip.name)
        _upscale_one(clip, dst)
        results.append(dst)

    log.info("画质处理完成，共 %d 段", len(results))
    return results
