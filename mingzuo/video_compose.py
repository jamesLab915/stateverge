"""FFmpeg 视频合成：片头卡 + 分段 Ken Burns + 烧录字幕 + 背景乐，长视频/Shorts 两种比例。

说明：v2 规格里的 ffmpeg-python 图（多路 zoompan 直接 concat、片头未实际绘制）在
实践中容易报错，这里改用稳定的“分段渲染 + concat + 终混”流水线，接口保持不变。
"""
import glob
import os
import random
import subprocess

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from config import (
    BGM_VOLUME,
    FFMPEG_PATH,
    FFPROBE_PATH,
    FINAL_CRF,
    FINAL_PRESET,
    FONT_PATH,
    INTRO_SECONDS,
    LONG_HEIGHT,
    LONG_WIDTH,
    SHORTS_HEIGHT,
    SHORTS_WIDTH,
    TITLE_FONT_PATH,
    VIDEO_FPS,
)

SECTION_ORDER = ["开场钩子", "作品背景", "细节解读", "历史影响", "金句收尾"]
BURN_SUBTITLES = True


# ── helpers ────────────────────────────────────────────────
def get_bgm() -> str | None:
    files = glob.glob("./assets/bgm/*.mp3") + glob.glob("./assets/bgm/*.m4a")
    return random.choice(files) if files else None


def _probe_duration(path: str) -> float:
    out = subprocess.run(
        [FFPROBE_PATH, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size, index=0) if path.lower().endswith(".ttc") else ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _tsize(draw, text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0], b[3] - b[1]


def calc_durations(sections: dict, total_audio_sec: float) -> list[float]:
    counts = [max(len(sections.get(s, "")), 50) for s in SECTION_ORDER]
    total = sum(counts)
    return [total_audio_sec * (c / total) for c in counts]


def _make_canvas(image_path: str, out_path: str, W: int, H: int) -> str:
    src = Image.open(image_path).convert("RGB")
    sw, sh = src.size
    cover = max(W / sw, H / sh)
    bg = src.resize((max(1, round(sw * cover)), max(1, round(sh * cover))), Image.LANCZOS)
    bx, by = (bg.size[0] - W) // 2, (bg.size[1] - H) // 2
    bg = bg.crop((bx, by, bx + W, by + H)).filter(ImageFilter.GaussianBlur(28))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    margin = 0.94
    contain = min((W * margin) / sw, (H * margin) / sh)
    fw, fh = max(1, round(sw * contain)), max(1, round(sh * contain))
    fg = src.resize((fw, fh), Image.LANCZOS)
    fx, fy = (W - fw) // 2, (H - fh) // 2
    canvas = bg.convert("RGB")
    canvas.paste(Image.new("RGB", (fw + 16, fh + 16), (12, 12, 14)), (fx - 8, fy - 8))
    canvas.paste(fg, (fx, fy))
    canvas.save(out_path, "JPEG", quality=92)
    return out_path


def _make_title_card(out_path: str, W: int, H: int, title: str, subtitle: str, channel: str) -> str:
    img = Image.new("RGB", (W, H), (8, 8, 10))
    d = ImageDraw.Draw(img)
    ft = _font(TITLE_FONT_PATH, int(H * 0.075))
    fs = _font(FONT_PATH, int(H * 0.035))
    fc = _font(FONT_PATH, int(H * 0.024))
    tw, th = _tsize(d, title, ft)
    d.text(((W - tw) // 2, H // 2 - th), title, font=ft, fill=(245, 245, 245))
    if subtitle:
        sw, _ = _tsize(d, subtitle, fs)
        d.text(((W - sw) // 2, H // 2 + th // 2), subtitle, font=fs, fill=(200, 180, 130))
    if channel:
        cw, _ = _tsize(d, channel, fc)
        d.text(((W - cw) // 2, int(H * 0.86)), channel, font=fc, fill=(140, 140, 150))
    img.save(out_path, "JPEG", quality=92)
    return out_path


_KB = [
    ("min(zoom+0.0008\\,1.5)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    ("max(1.12-0.0006*on\\,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
]


def _render_segment(canvas: str, dur: float, out: str, W: int, H: int, kb_idx: int, fade: bool, tmp: str) -> None:
    fps = VIDEO_FPS
    frames = max(1, int(dur * fps))
    upx, upy = int(W * 1.5), int(H * 1.5)
    z, x, y = _KB[kb_idx % len(_KB)]
    chain = (
        f"[0:v]scale={upx}:{upy},zoompan=z='{z}':x='{x}':y='{y}':"
        f"d={frames}:s={W}x{H}:fps={fps},format=yuv420p"
    )
    if fade:
        fo = max(0.0, dur - 0.6)
        chain += f",fade=t=in:st=0:d=0.6,fade=t=out:st={fo:.2f}:d=0.6"
    chain += "[v]"
    subprocess.run(
        [FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
         "-loop", "1", "-t", f"{dur:.3f}", "-i", canvas,
         "-filter_complex", chain, "-map", "[v]", "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(fps), "-t", f"{dur:.3f}", out],
        check=True, capture_output=True, text=True,
    )


def _ass_ts(t: float) -> str:
    cs = int(round(t * 100)); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def _wrap(text: str, n: int) -> list[str]:
    out, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= n and ch not in "，、":
            out.append(cur); cur = ""
    if cur:
        out.append(cur)
    return out


def _build_ass(sections: dict, durations: list[float], offset: float, W: int, H: int, out: str, max_chars: int) -> str:
    fsize = int(H * 0.040)
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial Unicode MS,{fsize},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,"
        f"0,0,0,0,100,100,0,0,1,3,1,2,80,80,{int(H*0.08)},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = []
    t = offset
    for i, sec in enumerate(SECTION_ORDER):
        text = (sections.get(sec, "") or "").replace("\n", "")
        dur = durations[i]
        if not text:
            t += dur
            continue
        lines = _wrap(text, max_chars)
        tot = sum(len(x) for x in lines) or 1
        lt = t
        for ln in lines:
            seg = dur * (len(ln) / tot)
            events.append(f"Dialogue: 0,{_ass_ts(lt)},{_ass_ts(lt + seg)},Default,,0,0,0,,{ln}")
            lt += seg
        t += dur
    with open(out, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return out


def compose_video(images, audio_path, sections, artwork_cn, artist, year, museum, mode="long") -> str:
    os.makedirs("./output", exist_ok=True)
    suffix = "_shorts" if mode == "shorts" else ""
    output_path = f"./output/{artwork_cn}{suffix}.mp4"
    W = SHORTS_WIDTH if mode == "shorts" else LONG_WIDTH
    H = SHORTS_HEIGHT if mode == "shorts" else LONG_HEIGHT

    audio_duration = _probe_duration(audio_path)
    durations = calc_durations(sections, audio_duration)

    work = f"./cache/_work/{artwork_cn}{suffix}"
    os.makedirs(work, exist_ok=True)

    segments: list[str] = []

    # 片头卡
    intro = f"{artwork_cn}  {artist}  {year}"
    title_card = _make_title_card(f"{work}/intro.jpg", W, H, f"{artwork_cn}", f"{artist} · {year}", f"现藏：{museum}")
    intro_seg = f"{work}/seg_00_intro.mp4"
    _render_segment(title_card, INTRO_SECONDS, intro_seg, W, H, 0, fade=True, tmp=work)
    segments.append(intro_seg)

    # 正文分段（图片循环）
    for i, _section in enumerate(SECTION_ORDER):
        img = images[i % len(images)]
        canvas = _make_canvas(img, f"{work}/canvas_{i:02d}.jpg", W, H)
        seg = f"{work}/seg_{i+1:02d}.mp4"
        _render_segment(canvas, durations[i], seg, W, H, i, fade=False, tmp=work)
        segments.append(seg)

    # concat（视频轨，无音频）
    list_file = f"{work}/_concat.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for s in segments:
            f.write(f"file '{os.path.abspath(s)}'\n")
    visuals = f"{work}/visuals.mp4"
    subprocess.run(
        [FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", visuals],
        check=True, capture_output=True, text=True,
    )

    # 终混：旁白(延后片头时长) + 背景乐 + 烧录字幕
    max_chars = 14 if mode == "shorts" else 20
    total = INTRO_SECONDS + audio_duration

    inputs = ["-i", visuals, "-i", audio_path]
    bgm = get_bgm()
    if bgm:
        inputs += ["-stream_loop", "-1", "-i", bgm]

    delay_ms = int(INTRO_SECONDS * 1000)
    afilters = [f"[1:a]adelay={delay_ms}|{delay_ms}[narr]"]
    if bgm:
        afilters.append(f"[2:a]volume={BGM_VOLUME}[bg]")
        afilters.append("[narr][bg]amix=inputs=2:duration=first:dropout_transition=0[a]")
        amap = "[a]"
    else:
        amap = "[narr]"

    if BURN_SUBTITLES:
        ass = _build_ass(sections, durations, INTRO_SECONDS, W, H, f"{work}/subs.ass", max_chars)
        ass_esc = ass.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        fonts_dir = os.path.dirname(FONT_PATH).replace(":", "\\:")
        vfilter = f"[0:v]ass=filename='{ass_esc}':fontsdir='{fonts_dir}'[v]"
        vmap = "[v]"
        filter_complex = ";".join(afilters + [vfilter])
    else:
        vmap = "0:v"
        filter_complex = ";".join(afilters)

    cmd = [
        FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", vmap, "-map", amap,
        "-c:v", "libx264", "-preset", FINAL_PRESET, "-crf", FINAL_CRF, "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", f"{total:.3f}", "-movflags", "+faststart",
        output_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        # 字幕/字体异常时去掉字幕重试
        if BURN_SUBTITLES:
            cmd2 = [
                FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
                *inputs, "-filter_complex", ";".join(afilters),
                "-map", "0:v", "-map", amap,
                "-c:v", "libx264", "-preset", FINAL_PRESET, "-crf", FINAL_CRF, "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-t", f"{total:.3f}", "-movflags", "+faststart", output_path,
            ]
            proc = subprocess.run(cmd2, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg 合成失败：{(proc.stderr or '')[:600]}")

    print(f"  ✓ 视频合成完成：{output_path}")
    return output_path
