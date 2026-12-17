"""Step 8 —— 视觉增强：Ken Burns、封面帧抽取、YouTube 缩略图。

输出目录 data/output/<trade>/<lang>/：
  final.mp4, thumbnail.jpg, thumbnail_source.jpg, visual_manifest.json
"""

from __future__ import annotations

import base64
import json
import random
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config import settings
from pipeline import ffmpeg
from pipeline.log import get_logger
from pipeline.step3_script import load_script

log = get_logger("step8_visual_polish")

THUMB_W, THUMB_H = 1280, 720
FRAME_SAMPLE_PCTS = (0.10, 0.25, 0.45, 0.65, 0.80)
FONT_BOLD_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/Library/Fonts/Arial.ttf",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_input_video(trade: str, lang: str, compose_path: Path | None = None) -> Path:
    """定位可用于增强的成片：episode final > compose 路径 > legacy 路径。"""
    episode_final = settings.final_video_path_for(trade, lang)
    legacy = settings.output_path_for(trade, lang)
    candidates = [episode_final, compose_path, legacy]
    for p in candidates:
        if p and Path(p).exists():
            return Path(p)
    raise RuntimeError(
        f"找不到 final.mp4 或合成成片。请先完成 compose，或确认路径存在：\n"
        f"  {episode_final}\n  {legacy}"
    )


def _laplacian_variance(gray: np.ndarray) -> float:
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    lap = (
        4 * gray[1:-1, 1:-1]
        - gray[0:-2, 1:-1]
        - gray[2:, 1:-1]
        - gray[1:-1, 0:-2]
        - gray[1:-1, 2:]
    )
    return float(lap.var())


def _score_frame(image_path: Path) -> float:
    """清晰度 + 亮度范围；过暗/过亮/近空白帧扣分。"""
    img = Image.open(image_path).convert("L")
    gray = np.array(img, dtype=np.float32)
    sharp = _laplacian_variance(gray)
    mean = float(gray.mean())
    std = float(gray.std())
    # 过暗 / 过亮 / 低对比（近空白）
    if mean < 25:
        return sharp * 0.15
    if mean > 235:
        return sharp * 0.25
    if std < 12:
        return sharp * 0.2
    brightness_bonus = min(std / 40.0, 1.0)
    return sharp * (0.7 + 0.3 * brightness_bonus)


def _extract_frame(video: Path, timestamp: float, dest: Path) -> None:
    ffmpeg.require("ffmpeg")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-ss", f"{timestamp:.3f}",
            "-i", str(video),
            "-vframes", "1",
            "-q:v", "2",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


def pick_best_frame(video: Path, work_dir: Path) -> Path:
    duration = ffmpeg.probe_duration(video)
    if duration <= 0:
        raise RuntimeError(f"无法读取视频时长：{video}")

    best_path: Path | None = None
    best_score = -1.0
    for pct in FRAME_SAMPLE_PCTS:
        ts = max(0.0, min(duration * pct, duration - 0.1))
        candidate = work_dir / f"candidate_{int(pct * 100):02d}.jpg"
        _extract_frame(video, ts, candidate)
        score = _score_frame(candidate)
        log.debug("帧 %.0f%% score=%.1f", pct * 100, score)
        if score > best_score:
            best_score = score
            best_path = candidate

    if not best_path:
        raise RuntimeError("未能抽取任何候选帧")
    log.info("选中最佳帧（score=%.1f）：%s", best_score, best_path.name)
    return best_path


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    paths = FONT_BOLD_CANDIDATES if bold else FONT_BOLD_CANDIDATES[1:]
    for fp in paths:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _thumbnail_lines(trade: str, lang: str, trade_info: dict[str, str], script: dict) -> tuple[str, str]:
    """主标题 + 副标题（英文 4-6 词总量，中文最多 8 字主标题）。"""
    if lang == "zh":
        main = (trade_info.get("name_zh") or script.get("title") or trade)[:8]
        subs = ["消失的职业", "被遗忘的手艺", "纪录片"]
        sub = next((s for s in subs if s != main), "消失的行业")
        return main, sub[:8]
    name = trade_info.get("name_en") or script.get("title") or trade
    words = name.replace("—", " ").replace("-", " ").split()
    if len(words) <= 3:
        main = " ".join(words[:3]).upper()
        sub = "VANISHING CRAFT"
    else:
        main = " ".join(words[:2]).upper()
        sub = " ".join(words[2:4]).upper() if len(words) > 2 else "FORGOTTEN TRADE"
    # 控制英文词数
    main_w = main.split()
    sub_w = sub.split()
    if len(main_w) + len(sub_w) > 6:
        sub = " ".join(sub_w[: max(1, 6 - len(main_w))])
    return main, sub


def _fit_cover(img: Image.Image, w: int, h: int) -> Image.Image:
    src = img.copy()
    src_ratio = src.width / src.height
    dst_ratio = w / h
    if src_ratio > dst_ratio:
        new_h = h
        new_w = int(h * src_ratio)
    else:
        new_w = w
        new_h = int(w / src_ratio)
    src = src.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - w) // 2
    top = (new_h - h) // 2
    return src.crop((left, top, left + w, top + h))


def _wrap_text(text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [text]
    lines: list[str] = []
    current = words[0]
    dummy = Image.new("RGB", (1, 1))
    draw = ImageDraw.Draw(dummy)
    for word in words[1:]:
        trial = f"{current} {word}"
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def compose_thumbnail_from_image(
    source: Path,
    dest: Path,
    title: str,
    subtitle: str,
) -> None:
    base = Image.open(source).convert("RGB")
    canvas = _fit_cover(base, THUMB_W, THUMB_H)
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    grad = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    draw_grad = ImageDraw.Draw(grad)
    for y in range(THUMB_H):
        # 底部 + 左侧渐变
        t_bottom = max(0.0, (y - THUMB_H * 0.45) / (THUMB_H * 0.55))
        alpha_b = int(200 * t_bottom)
        for x in range(THUMB_W):
            t_left = max(0.0, 1.0 - x / (THUMB_W * 0.55))
            alpha = min(255, alpha_b + int(80 * t_left))
            grad.putpixel((x, y), (0, 0, 0, alpha))
    overlay = Image.alpha_composite(overlay, grad)
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(canvas)

    title_font = _load_font(64, bold=True)
    sub_font = _load_font(36, bold=False)
    margin = 48
    max_text_w = THUMB_W - margin * 2
    title_lines = _wrap_text(title, title_font, max_text_w)
    sub_lines = _wrap_text(subtitle, sub_font, max_text_w)

    y = THUMB_H - margin
    for line in reversed(sub_lines):
        bbox = draw.textbbox((0, 0), line, font=sub_font)
        lh = bbox[3] - bbox[1]
        y -= lh + 6
        draw.text((margin, y), line, font=sub_font, fill=(220, 220, 220, 255))
    y -= 12
    for line in reversed(title_lines):
        bbox = draw.textbbox((0, 0), line, font=title_font)
        lh = bbox[3] - bbox[1]
        y -= lh + 4
        draw.text((margin, y), line, font=title_font, fill=(255, 248, 240, 255))

    canvas.convert("RGB").save(dest, "JPEG", quality=92, optimize=True)


def _ai_image_prompt(
    trade: str,
    lang: str,
    trade_info: dict[str, str],
    script: dict,
    metadata: dict | None,
) -> str:
    name = trade_info.get("name_zh") if lang == "zh" else trade_info.get("name_en")
    title = script.get("title", name)
    excerpt = " ".join(script.get("segments", [])[:3])[:400]
    return (
        f"cinematic historical documentary thumbnail, vanishing trade {name}, "
        f"{title}, archival atmosphere, dramatic lighting, warm cinematic tone, "
        f"high contrast, YouTube documentary cover, 16:9, photorealistic film still, "
        f"historic workplace scene, emotional but dignified, "
        f"context: {excerpt[:200]}, "
        f"no watermark, no logo, no text, no distorted face, no extra fingers"
    )


def generate_ai_thumbnail_source(
    trade: str,
    lang: str,
    trade_info: dict[str, str],
    script: dict,
    metadata: dict | None,
    dest: Path,
) -> bool:
    if not settings.openai_api_key:
        log.warning("无 OPENAI_API_KEY，AI 缩略图 fallback 到 frame 模式")
        return False
    try:
        from openai import OpenAI  # type: ignore
    except ImportError:
        log.warning("缺少 openai 库，AI 缩略图 fallback 到 frame 模式")
        return False

    prompt = _ai_image_prompt(trade, lang, trade_info, script, metadata)
    client = OpenAI(api_key=settings.openai_api_key)
    log.info("调用 OpenAI 图像 API 生成缩略图底图…")
    try:
        # gpt-image-1 优先；旧环境可回退 dall-e-3
        for model, size in [("gpt-image-1", "1536x1024"), ("dall-e-3", "1792x1024")]:
            try:
                resp = client.images.generate(
                    model=model,
                    prompt=prompt,
                    size=size,
                    quality="high" if model == "gpt-image-1" else "standard",
                    n=1,
                )
                item = resp.data[0]
                if item.b64_json:
                    raw = base64.b64decode(item.b64_json)
                    dest.write_bytes(raw)
                    log.info("AI 缩略图底图已生成（%s）", model)
                    return True
                if item.url:
                    import requests

                    r = requests.get(item.url, timeout=120)
                    r.raise_for_status()
                    dest.write_bytes(r.content)
                    log.info("AI 缩略图底图已生成（%s）", model)
                    return True
            except Exception as exc:  # noqa: BLE001
                log.warning("模型 %s 失败：%s", model, exc)
                continue
    except Exception as exc:  # noqa: BLE001
        log.warning("AI 缩略图生成失败：%s", exc)
    return False


def apply_ken_burns(
    input_video: Path,
    output_video: Path,
    duration: float | None = None,
    seed: str = "",
) -> None:
    """轻微 Ken Burns：zoom 1.00→1.06 + 确定性随机平移。"""
    ffmpeg.require("ffmpeg")
    dur = duration or ffmpeg.probe_duration(input_video)
    if dur <= 0:
        raise RuntimeError(f"无法读取视频时长：{input_video}")

    fps = settings.video_fps
    total_frames = max(int(dur * fps), 2)
    denom = max(total_frames - 1, 1)
    rng = random.Random(seed or str(input_video))
    pan = rng.choice(["left", "right", "up", "down"])

    z_expr = f"min(1+0.06*on/{denom},1.06)"
    if pan == "right":
        x_expr = f"(iw-iw/zoom)*on/{denom}"
        y_expr = "(ih-ih/zoom)/2"
    elif pan == "left":
        x_expr = f"(iw-iw/zoom)*(1-on/{denom})"
        y_expr = "(ih-ih/zoom)/2"
    elif pan == "down":
        x_expr = "(iw-iw/zoom)/2"
        y_expr = f"(ih-ih/zoom)*on/{denom}"
    else:
        x_expr = "(iw-iw/zoom)/2"
        y_expr = f"(ih-ih/zoom)*(1-on/{denom})"

    vf = (
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':"
        f"d=1:s={settings.video_width}x{settings.video_height}:fps={fps}"
    )
    log.info("Ken Burns（%s, %d frames）…", pan, total_frames)
    ffmpeg.run(
        [
            "ffmpeg", "-y",
            "-i", str(input_video),
            "-vf", vf,
            *ffmpeg.video_encode_args(),
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            str(output_video),
        ]
    )


def run(
    trade: str,
    lang: str,
    trade_info: dict[str, str],
    compose_path: Path,
    script_path: Path,
    *,
    generate_thumbnail: bool = False,
    thumbnail_mode: str = "frame",
    ken_burns: bool = False,
) -> Path:
    """执行视觉增强，返回 final.mp4 路径。"""
    out_dir = settings.episode_output_dir_for(trade, lang)
    out_dir.mkdir(parents=True, exist_ok=True)

    final_path = out_dir / "final.mp4"
    thumb_path = out_dir / "thumbnail.jpg"
    thumb_source_path = out_dir / "thumbnail_source.jpg"
    manifest_path = out_dir / "visual_manifest.json"
    backup_path = out_dir / "final.before_kenburns.mp4"

    input_video = resolve_input_video(trade, lang, compose_path)
    script = load_script(script_path)
    metadata: dict | None = None

    working_video = input_video
    ken_applied = False

    if ken_burns:
        if input_video.resolve() != final_path.resolve():
            shutil.copy2(input_video, final_path)
            working_video = final_path
        shutil.copy2(working_video, backup_path)
        tmp_out = out_dir / "final.kenburns.tmp.mp4"
        apply_ken_burns(
            working_video,
            tmp_out,
            seed=f"{trade}_{lang}",
        )
        shutil.move(str(tmp_out), str(final_path))
        working_video = final_path
        ken_applied = True
        log.info("Ken Burns 完成，备份：%s", backup_path.name)
    elif not final_path.exists():
        if input_video.resolve() != final_path.resolve():
            shutil.copy2(input_video, final_path)
        working_video = final_path

    effective_mode = thumbnail_mode
    if generate_thumbnail:
        title_main, title_sub = _thumbnail_lines(trade, lang, trade_info, script)
        ai_ok = False
        if thumbnail_mode == "ai":
            ai_ok = generate_ai_thumbnail_source(
                trade, lang, trade_info, script, metadata, thumb_source_path
            )
            if not ai_ok:
                effective_mode = "frame"
        if effective_mode == "frame":
            with tempfile.TemporaryDirectory(prefix="vt_thumb_") as tmp:
                best = pick_best_frame(working_video, Path(tmp))
                shutil.copy2(best, thumb_source_path)
        compose_thumbnail_from_image(thumb_source_path, thumb_path, title_main, title_sub)
        log.info("缩略图：%s", thumb_path)

    manifest: dict[str, Any] = {
        "trade": trade,
        "lang": lang,
        "thumbnail_mode": effective_mode if generate_thumbnail else None,
        "thumbnail_path": str(thumb_path) if thumb_path.exists() else None,
        "thumbnail_source_path": str(thumb_source_path) if thumb_source_path.exists() else None,
        "ken_burns_applied": ken_applied,
        "final_video_path": str(final_path if final_path.exists() else working_video),
        "created_at": _now_iso(),
        "status": "done",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = final_path if final_path.exists() else working_video
    log.info("视觉增强完成：%s", result)
    return result
