"""Compose the final video with ffmpeg.

Ken Burns zoom on the artwork + persistent credit lower-third + timed subtitle
overlays (rendered with PIL so CJK always shows) + narration audio. Also exports
an SRT (deliverable) and a 1280x720 thumbnail.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        if path.lower().endswith(".ttc"):
            return ImageFont.truetype(path, size, index=0)
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _wrap(text: str, max_chars: int) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    # character-based wrap works for CJK; keeps latin words mostly intact
    lines: list[str] = []
    cur = ""
    for ch in text:
        cur += ch
        if len(cur) >= max_chars and ch not in "，。、":
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    return lines


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def make_art_canvas(
    image_path: Path,
    out_path: Path,
    *,
    width: int,
    height: int,
) -> Path:
    """Full artwork centered on a blurred, darkened fill of itself (no cropping)."""
    src = Image.open(image_path).convert("RGB")
    sw, sh = src.size

    cover = max(width / sw, height / sh)
    bg = src.resize((max(1, round(sw * cover)), max(1, round(sh * cover))), Image.LANCZOS)
    bx = (bg.size[0] - width) // 2
    by = (bg.size[1] - height) // 2
    bg = bg.crop((bx, by, bx + width, by + height))
    bg = bg.filter(ImageFilter.GaussianBlur(28))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)

    margin = 0.92  # leave a little breathing room around the artwork
    contain = min((width * margin) / sw, (height * margin) / sh)
    fw, fh = max(1, round(sw * contain)), max(1, round(sh * contain))
    fg = src.resize((fw, fh), Image.LANCZOS)

    canvas = bg.convert("RGB")
    fx, fy = (width - fw) // 2, (height - fh) // 2
    # soft frame: dark border behind the artwork
    border = Image.new("RGB", (fw + 16, fh + 16), (10, 10, 12))
    canvas.paste(border, (fx - 8, fy - 8))
    canvas.paste(fg, (fx, fy))
    canvas.save(out_path, "JPEG", quality=92)
    return out_path


def make_credit_png(
    out_path: Path,
    *,
    width: int,
    height: int,
    title: str,
    artist: str,
    date: str,
    credit: str,
    font_path: str,
    title_font_path: str,
) -> Path:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    f_title = _font(title_font_path, 52)
    f_meta = _font(font_path, 32)
    f_credit = _font(font_path, 22)

    pad = 36
    line2 = " · ".join(x for x in (artist, date) if x)
    lines = [(title, f_title)]
    if line2:
        lines.append((line2, f_meta))
    if credit:
        lines.append((credit, f_credit))

    widths = [_text_size(draw, t, f)[0] for t, f in lines]
    heights = [_text_size(draw, t, f)[1] for t, f in lines]
    panel_w = min(width - 80, max(widths) + pad * 2)
    panel_h = sum(heights) + pad * 2 + (len(lines) - 1) * 12
    x0, y0 = 48, height - panel_h - 56
    draw.rounded_rectangle([x0, y0, x0 + panel_w, y0 + panel_h], radius=18, fill=(0, 0, 0, 150))

    y = y0 + pad
    for (t, f), h in zip(lines, heights):
        draw.text((x0 + pad, y), t, font=f, fill=(255, 255, 255, 235))
        y += h + 12
    img.save(out_path)
    return out_path


def make_subtitle_png(
    text: str,
    out_path: Path,
    *,
    width: int,
    height: int,
    font_path: str,
) -> Path:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = _font(font_path, 48)
    rows = _wrap(text, max_chars=20)
    row_h = _text_size(draw, "测试Ag", font)[1] + 16
    block_h = row_h * len(rows)
    y = height - 210 - block_h
    for row in rows:
        w, _ = _text_size(draw, row, font)
        x = (width - w) // 2
        # outline for readability over any artwork
        for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (0, 0)):
            fill = (0, 0, 0, 220) if (dx or dy) else (255, 255, 255, 250)
            draw.text((x + dx, y + dy), row, font=font, fill=fill)
        y += row_h
    img.save(out_path)
    return out_path


def make_thumbnail(
    image_path: Path,
    out_path: Path,
    *,
    title: str,
    subtitle: str,
    font_path: str,
    title_font_path: str,
    width: int = 1280,
    height: int = 720,
) -> Path:
    base = Image.open(image_path).convert("RGB")
    bw, bh = base.size
    scale = max(width / bw, height / bh)
    base = base.resize((round(bw * scale), round(bh * scale)), Image.LANCZOS)
    left = (base.size[0] - width) // 2
    # bias upward: portraits/faces usually sit in the upper-middle of the canvas
    top = int((base.size[1] - height) * 0.18)
    base = base.crop((left, top, left + width, top + height))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle([0, height - 260, width, height], fill=(0, 0, 0, 130))
    f_title = _font(title_font_path, 96)
    f_sub = _font(font_path, 44)
    draw.text((48, height - 230), title[:12], font=f_title, fill=(255, 255, 255, 255))
    if subtitle:
        draw.text((52, height - 96), subtitle[:18], font=f_sub, fill=(245, 220, 150, 255))
    out = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    out.save(out_path, "JPEG", quality=90)
    return out_path


def seconds_to_srt(ts: float) -> str:
    ms = int(round(ts * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def distribute_timings(lines: list[str], duration: float, *, lead: float = 0.25) -> list[tuple[float, float]]:
    lines = [ln for ln in lines if ln.strip()]
    if not lines:
        return []
    usable = max(1.0, duration - lead)
    total_chars = sum(max(1, len(ln)) for ln in lines)
    timings: list[tuple[float, float]] = []
    t = lead
    for ln in lines:
        share = max(1, len(ln)) / total_chars
        dur = usable * share
        timings.append((t, min(duration, t + dur)))
        t += dur
    return timings


def write_srt(lines: list[str], timings: list[tuple[float, float]], out_path: Path) -> Path:
    blocks = []
    for i, (ln, (start, end)) in enumerate(zip(lines, timings), start=1):
        blocks.append(f"{i}\n{seconds_to_srt(start)} --> {seconds_to_srt(end)}\n{ln}\n")
    out_path.write_text("\n".join(blocks), encoding="utf-8")
    return out_path


def _ass_ts(ts: float) -> str:
    cs = int(round(ts * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass(
    lines: list[str],
    timings: list[tuple[float, float]],
    out_path: Path,
    *,
    width: int,
    height: int,
    font_name: str,
    font_size: int,
    margin_v: int,
) -> Path:
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{font_name},{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,"
        f"0,0,0,0,100,100,0,0,1,3,1,2,80,80,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = []
    for ln, (start, end) in zip(lines, timings):
        text = ln.replace("\n", "\\N")
        events.append(f"Dialogue: 0,{_ass_ts(start)},{_ass_ts(end)},Default,,0,0,0,,{text}")
    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_path


def _escape_filter_path(p: Path) -> str:
    s = str(p)
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def make_title_card(
    out_path: Path,
    *,
    width: int,
    height: int,
    title: str,
    artist: str,
    year: str,
    channel: str,
    font_path: str,
    title_font_path: str,
) -> Path:
    img = Image.new("RGB", (width, height), (8, 8, 10))
    draw = ImageDraw.Draw(img)
    f_title = _font(title_font_path, 100)
    f_meta = _font(font_path, 44)
    f_chan = _font(font_path, 30)

    tw, th = _text_size(draw, title, f_title)
    draw.text(((width - tw) // 2, height // 2 - th), title, font=f_title, fill=(245, 245, 245))
    meta = " · ".join(x for x in (artist, year) if x)
    if meta:
        mw, _ = _text_size(draw, meta, f_meta)
        draw.text(((width - mw) // 2, height // 2 + 40), meta, font=f_meta, fill=(200, 180, 130))
    if channel:
        cw, _ = _text_size(draw, channel, f_chan)
        draw.text(((width - cw) // 2, height - 90), channel, font=f_chan, fill=(140, 140, 150))
    img.save(out_path, "JPEG", quality=92)
    return out_path


def make_outro_card(
    out_path: Path,
    *,
    width: int,
    height: int,
    channel: str,
    cta: str,
    font_path: str,
    title_font_path: str,
) -> Path:
    img = Image.new("RGB", (width, height), (8, 8, 10))
    draw = ImageDraw.Draw(img)
    f_chan = _font(title_font_path, 92)
    f_cta = _font(font_path, 48)
    cw, ch = _text_size(draw, channel, f_chan)
    draw.text(((width - cw) // 2, height // 2 - ch), channel, font=f_chan, fill=(245, 245, 245))
    if cta:
        for i, line in enumerate(_wrap(cta, 18)):
            lw, _ = _text_size(draw, line, f_cta)
            draw.text(((width - lw) // 2, height // 2 + 30 + i * 64), line, font=f_cta, fill=(200, 180, 130))
    img.save(out_path, "JPEG", quality=92)
    return out_path


def render_shot(
    *,
    image_path: Path,
    audio_path: Path | None,
    duration: float,
    subtitle_lines: list[str],
    credit_png: Path | None,
    out_path: Path,
    work_dir: Path,
    cfg: dict[str, Any],
    zoom_in: bool = True,
    fade: bool = False,
    fit_mode: str | None = None,
    shot_id: str = "shot",
) -> dict[str, Any]:
    """Render one segment (image + audio + optional burned subs/credit) with fixed encode params."""
    W = int(cfg.get("output_width", 1920))
    H = int(cfg.get("output_height", 1080))
    fps = int(cfg.get("fps", 30))
    zoom = float(cfg.get("kenburns_zoom", 0.12))
    frames = max(1, round(fps * duration))
    fit = fit_mode or str(cfg.get("fit_mode", "blur_pad"))

    if fit == "cover":
        up = max(W, int(W * 1.5))
        upx, upy = up, round(up * H / W)
        bg_chain = f"[0:v]scale={upx}:{upy}:force_original_aspect_ratio=increase,crop={upx}:{upy},"
        vinput = str(image_path)
    else:
        canvas = make_art_canvas(image_path, work_dir / f"{shot_id}_canvas.jpg", width=W, height=H)
        bg_chain = "[0:v]"
        vinput = str(canvas)

    if zoom_in:
        zexpr = f"min(1+{zoom}*on/{frames}\\,{1 + zoom:.3f})"
    else:
        zexpr = f"max({1 + zoom:.3f}-{zoom}*on/{frames}\\,1)"

    chain = (
        f"{bg_chain}zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={W}x{H}:fps={fps},format=yuv420p[bg]"
    )
    last = "[bg]"
    if credit_png is not None:
        chain += f";[bg][2:v]overlay=0:0[v0]"
        last = "[v0]"

    lines = [ln.strip() for ln in (subtitle_lines or []) if ln.strip()]
    burn = bool(cfg.get("burn_subtitles", True)) and bool(lines)
    if burn:
        timings = distribute_timings(lines, duration)
        ass_path = write_ass(
            lines, timings, work_dir / f"{shot_id}.ass",
            width=W, height=H,
            font_name=str(cfg.get("subtitle_font_name", "Arial Unicode MS")),
            font_size=int(cfg.get("subtitle_font_size", 52)),
            margin_v=int(cfg.get("subtitle_margin_v", 90)),
        )
        fonts_dir = _escape_filter_path(Path(str(cfg.get("subtitle_fonts_dir", "/Library/Fonts"))))
        chain += f";{last}ass=filename='{_escape_filter_path(ass_path)}':fontsdir='{fonts_dir}'[vs]"
        last = "[vs]"
    if fade:
        fo = max(0.0, duration - 0.6)
        chain += f";{last}fade=t=in:st=0:d=0.6,fade=t=out:st={fo:.2f}:d=0.6[vf]"
        last = "[vf]"

    inputs = ["-loop", "1", "-t", f"{duration:.3f}", "-i", vinput]
    if audio_path is not None:
        inputs += ["-i", str(audio_path)]
        amap = "1:a"
        if credit_png is not None:
            inputs += ["-loop", "1", "-t", f"{duration:.3f}", "-i", str(credit_png)]
    else:
        inputs += ["-f", "lavfi", "-t", f"{duration:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        amap = "1:a"
        if credit_png is not None:
            inputs += ["-loop", "1", "-t", f"{duration:.3f}", "-i", str(credit_png)]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", chain,
        "-map", last, "-map", amap,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", f"{duration:.3f}",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or "")[:800]}
    return {"ok": True, "output": str(out_path), "duration": duration, "subtitles_burned": burn}


def concat_segments(segments: list[Path], out_path: Path, work_dir: Path) -> dict[str, Any]:
    list_file = work_dir / "_concat.txt"
    list_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in segments) + "\n", encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    copy_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", "-movflags", "+faststart", str(out_path),
    ]
    proc = subprocess.run(copy_cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        return {"ok": True, "output": str(out_path), "mode": "copy"}
    # fallback: re-encode concat for robustness
    inputs: list[str] = []
    for p in segments:
        inputs += ["-i", str(p)]
    n = len(segments)
    streams = "".join(f"[{i}:v][{i}:a]" for i in range(n))
    filt = f"{streams}concat=n={n}:v=1:a=1[v][a]"
    enc_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs, "-filter_complex", filt,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_path),
    ]
    proc2 = subprocess.run(enc_cmd, capture_output=True, text=True)
    if proc2.returncode != 0:
        return {"ok": False, "error": (proc2.stderr or "")[:800]}
    return {"ok": True, "output": str(out_path), "mode": "reencode"}


def render_video(
    *,
    image_path: Path,
    voice_wav: Path,
    duration: float,
    subtitle_lines: list[str],
    credit_png: Path,
    out_path: Path,
    work_dir: Path,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    W = int(cfg.get("output_width", 1920))
    H = int(cfg.get("output_height", 1080))
    fps = int(cfg.get("fps", 30))
    zoom = float(cfg.get("kenburns_zoom", 0.12))
    frames = max(1, round(fps * duration))

    lines = [ln.strip() for ln in (subtitle_lines or []) if ln.strip()]
    timings = distribute_timings(lines, duration)
    burn = bool(cfg.get("burn_subtitles", True)) and bool(lines)

    fit_mode = str(cfg.get("fit_mode", "blur_pad"))
    zexpr = f"min(1+{zoom}*on/{frames}\\,{1 + zoom:.3f})"

    if fit_mode == "cover":
        up = max(W, int(W * 1.5))
        upx, upy = up, round(up * H / W)
        bg_chain = f"[0:v]scale={upx}:{upy}:force_original_aspect_ratio=increase,crop={upx}:{upy},"
        video_input = str(image_path)
    else:
        # full artwork on a blurred fill of itself — precomposed once for speed/no cropping
        canvas = make_art_canvas(image_path, work_dir / "canvas.jpg", width=W, height=H)
        bg_chain = "[0:v]"
        video_input = str(canvas)

    vchain = (
        f"{bg_chain}zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={W}x{H}:fps={fps},format=yuv420p[bg];"
        "[bg][2:v]overlay=0:0[v0]"
    )
    inputs = [
        "-loop", "1", "-t", f"{duration:.3f}", "-i", video_input,
        "-i", str(voice_wav),
        "-loop", "1", "-t", f"{duration:.3f}", "-i", str(credit_png),
    ]

    def _run(chain: str, out_label: str) -> subprocess.CompletedProcess:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            *inputs,
            "-filter_complex", chain,
            "-map", out_label, "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{duration:.3f}",
            "-movflags", "+faststart",
            str(out_path),
        ]
        return subprocess.run(cmd, capture_output=True, text=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)

    if burn:
        ass_path = write_ass(
            lines,
            timings,
            work_dir / "subtitles.ass",
            width=W,
            height=H,
            font_name=str(cfg.get("subtitle_font_name", "Arial Unicode MS")),
            font_size=int(cfg.get("subtitle_font_size", 52)),
            margin_v=int(cfg.get("subtitle_margin_v", 90)),
        )
        fonts_dir = _escape_filter_path(Path(str(cfg.get("subtitle_fonts_dir", "/Library/Fonts"))))
        sub_chain = vchain + f";[v0]ass=filename='{_escape_filter_path(ass_path)}':fontsdir='{fonts_dir}'[v]"
        proc = _run(sub_chain, "[v]")
        if proc.returncode == 0:
            return {"ok": True, "output": str(out_path), "duration": duration, "subtitles_burned": True}
        # fall back to no subtitles if libass/font failed
        proc = _run(vchain, "[v0]")
        if proc.returncode == 0:
            return {"ok": True, "output": str(out_path), "duration": duration, "subtitles_burned": False}
        return {"ok": False, "error": (proc.stderr or "")[:800]}

    proc = _run(vchain, "[v0]")
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or "")[:800]}
    return {"ok": True, "output": str(out_path), "duration": duration, "subtitles_burned": False}
