#!/usr/bin/env python3
"""Render 张子维 upload MV: footage + Suno audio + burned title & ASR-synced lyrics."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_NYC_AUTO = Path(__file__).resolve().parent
_SCRIPTS = _NYC_AUTO.parent
for p in (_NYC_AUTO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stateverge_oneclick_video import (  # noqa: E402
    _build_fontsdir,
    burn_ass_subtitles,
    find_chinese_font,
    fmt_ts_ass,
    write_utf8_text,
)

_REPO = Path(__file__).resolve().parents[2]
ALBUM_DOCS = _REPO / "docs/stateverge_music/zhang_ziwei/album_01_sanchongdaiji"
DEFAULT_RENDER_ROOT = Path("/Volumes/SV_CACHE/renders/zhang_ziwei_mvs")
DEFAULT_AUDIO_ROOT = Path(
    "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/zhang_ziwei_album_01_sanchongdaiji"
)
SECTION_RE = re.compile(r"^\[[^\]]+\]\s*$")


def log(msg: str) -> None:
    print(f"[ziwei-mv] {msg}", flush=True)


def slugify(title: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "_", title).strip("_").lower()
    return s[:48] or "untitled"


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float((r.stdout or "").strip())
    except ValueError:
        return 0.0


def parse_lyrics_md(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    block = ""
    if "```" in text:
        block = text.split("```", 2)[1]
        if block.startswith("\n"):
            block = block[1:]
    else:
        block = text
    lines: list[str] = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line or SECTION_RE.match(line):
            continue
        lines.append(line)
    if not lines:
        raise RuntimeError(f"no lyric lines in {path}")
    return lines


def track_doc_path(title: str) -> Path | None:
    for p in ALBUM_DOCS.glob(f"*_{title}.md"):
        return p
    for p in sorted(ALBUM_DOCS.glob("*.md")):
        if p.name == "README.md":
            continue
        if title in p.read_text(encoding="utf-8")[:200]:
            return p
    return None


def _norm_zh(text: str) -> str:
    text = re.sub(r"\s+", "", text)
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text)


def extract_audio_wav(src: Path, out_wav: Path) -> None:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )


def transcribe_asr(wav: Path, work: Path, *, model_size: str) -> list[tuple[float, float, str]]:
    work.mkdir(parents=True, exist_ok=True)
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper not installed. Run: "
            ".venv-youtube/bin/pip install faster-whisper"
        ) from exc

    log(f"ASR faster-whisper model={model_size}")
    model = WhisperModel(model_size, device="auto", compute_type="auto")
    segments, info = model.transcribe(
        str(wav),
        language="zh",
        task="transcribe",
        vad_filter=True,
        word_timestamps=False,
        initial_prompt="华语歌曲，男声演唱，普通话歌词。",
    )
    cues: list[tuple[float, float, str]] = []
    for seg in segments:
        text = (seg.text or "").strip()
        if text:
            cues.append((float(seg.start), float(seg.end), text))
    log(
        f"ASR segments={len(cues)} lang={info.language} "
        f"dur={info.duration:.1f}s"
    )
    if not cues:
        raise RuntimeError("ASR produced no segments")
    (work / "asr_segments.json").write_text(
        json.dumps(
            [{"start": a, "end": b, "text": t} for a, b, t in cues],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return cues


def _char_timeline(cues: list[tuple[float, float, str]]) -> list[tuple[str, float, float]]:
    out: list[tuple[str, float, float]] = []
    for start, end, text in cues:
        nz = _norm_zh(text)
        if not nz:
            continue
        span = max(end - start, 0.08)
        for i, ch in enumerate(nz):
            cs = start + span * i / len(nz)
            ce = start + span * (i + 1) / len(nz)
            out.append((ch, cs, ce))
    return out


def _best_fuzzy_index(hay: str, needle: str, start: int) -> int:
    if not needle:
        return start
    idx = hay.find(needle, start)
    if idx >= 0:
        return idx
    # sliding window: pick offset with max common prefix length
    best_i, best_score = start, -1
    max_off = min(len(hay) - len(needle), start + max(len(needle) * 3, 40))
    for i in range(start, max(start, max_off) + 1):
        if i + len(needle) > len(hay):
            break
        score = sum(1 for a, b in zip(needle, hay[i : i + len(needle)]) if a == b)
        if score > best_score:
            best_score = score
            best_i = i
    return best_i


def align_lyrics_to_asr(
    lyric_lines: list[str],
    asr_cues: list[tuple[float, float, str]],
) -> list[tuple[float, float, str]]:
    char_times = _char_timeline(asr_cues)
    if not char_times:
        raise RuntimeError("ASR char timeline empty")

    asr_str = "".join(c[0] for c in char_times)
    vocal_start = asr_cues[0][0]
    vocal_end = asr_cues[-1][1]
    total_chars = sum(len(_norm_zh(l)) for l in lyric_lines)
    pos = 0
    aligned: list[tuple[float, float, str]] = []

    for line in lyric_lines:
        nl = _norm_zh(line)
        if not nl:
            continue
        idx = _best_fuzzy_index(asr_str, nl, pos)
        end_idx = min(idx + len(nl), len(char_times))
        if end_idx <= idx:
            # proportional fallback within vocal window
            used = sum(len(_norm_zh(t)) for _, _, t in aligned)
            frac0 = used / max(total_chars, 1)
            frac1 = (used + len(nl)) / max(total_chars, 1)
            start_t = vocal_start + (vocal_end - vocal_start) * frac0
            end_t = vocal_start + (vocal_end - vocal_start) * frac1
        else:
            start_t = char_times[idx][1]
            end_t = char_times[end_idx - 1][2]
        end_t = max(end_t, start_t + 1.2)
        aligned.append((start_t, end_t, line))
        pos = max(pos, end_idx)

    return aligned


def write_mv_ass(
    *,
    ass_path: Path,
    font_name: str,
    song_title: str,
    artist: str,
    lyric_cues: list[tuple[float, float, str]],
    title_start: float = 0.8,
    title_end: float = 6.0,
) -> None:
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{font_name},58,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,3,1,8,80,80,120,1
Style: Lyrics,{font_name},44,&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,72,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body = [header.rstrip()]
    title_text = f"《{song_title}》\\N{artist}"
    body.append(
        f"Dialogue: 0,{fmt_ts_ass(title_start)},{fmt_ts_ass(title_end)},Title,,0,0,0,,{title_text}"
    )
    for start, end, text in lyric_cues:
        esc = text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
        body.append(
            f"Dialogue: 0,{fmt_ts_ass(start)},{fmt_ts_ass(end)},Lyrics,,0,0,0,,{esc}"
        )
    write_utf8_text(ass_path, "\n".join(body) + "\n")


def compose_base_mv(
    *,
    footage: Path,
    audio: Path,
    out_mp4: Path,
    ss: float = 45.0,
) -> None:
    dur = ffprobe_duration(audio)
    if dur <= 0:
        raise RuntimeError(f"invalid audio duration: {audio}")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        "scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            str(ss),
            "-i",
            str(footage),
            "-i",
            str(audio),
            "-t",
            f"{dur:.3f}",
            "-vf",
            vf,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "22",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--title", required=True, help="Song title, e.g. 望北高架")
    ap.add_argument("--track", type=int, default=0, help="Album track number for audio file")
    ap.add_argument("--audio", type=Path, default=None)
    ap.add_argument("--footage", type=Path, default=None)
    ap.add_argument("--lyrics", type=Path, default=None)
    ap.add_argument("--composed", type=Path, default=None, help="Skip compose; burn subs onto this mp4")
    ap.add_argument("--out", type=Path, default=None, help="Final mp4 with burned subs")
    ap.add_argument("--render-root", type=Path, default=DEFAULT_RENDER_ROOT)
    ap.add_argument("--artist", default="张子维 Ziwei Zhang")
    ap.add_argument("--model-size", default="medium", help="faster-whisper model size")
    ap.add_argument("--footage-ss", type=float, default=45.0)
    args = ap.parse_args()

    slug = slugify(args.title)
    render_root = args.render_root.expanduser()
    render_root.mkdir(parents=True, exist_ok=True)
    work = render_root / f"_work_{slug}"
    work.mkdir(parents=True, exist_ok=True)

    lyrics_path = args.lyrics
    if lyrics_path is None:
        lyrics_path = track_doc_path(args.title)
    if lyrics_path is None or not lyrics_path.is_file():
        print(f"ERROR: lyrics not found for {args.title!r}", file=sys.stderr)
        return 2
    lyric_lines = parse_lyrics_md(lyrics_path)
    log(f"lyrics={lyrics_path.name} lines={len(lyric_lines)}")

    audio = args.audio
    if audio is None:
        if args.track > 0:
            audio = DEFAULT_AUDIO_ROOT / f"zhang_ziwei_album_01_sanchongdaiji_{args.track:03d}.mp3"
        else:
            audio = DEFAULT_AUDIO_ROOT / "zhang_ziwei_album_01_sanchongdaiji_001.mp3"
    audio = audio.expanduser().resolve()
    if not audio.is_file():
        print(f"ERROR: audio missing: {audio}", file=sys.stderr)
        return 2

    composed = args.composed
    if composed is None:
        composed = render_root / f"ziwei_{slug}_composed.mp4"
    else:
        composed = composed.expanduser().resolve()

    final_out = args.out or (render_root / f"ziwei_{slug}_final.mp4")
    final_out = final_out.expanduser().resolve()

    if not composed.is_file():
        footage = args.footage
        if footage is None:
            from zhang_ziwei_mv_materials import resolve_mv_plan, scan_footage_candidates

            plan = resolve_mv_plan(song_title=args.title, era="")
            cands = scan_footage_candidates(plan, limit=5)
            if not cands:
                print("ERROR: no footage candidates", file=sys.stderr)
                return 3
            footage = cands[0]
        footage = footage.expanduser().resolve()
        log(f"compose footage={footage.name} audio={audio.name}")
        compose_base_mv(
            footage=footage, audio=audio, out_mp4=composed, ss=args.footage_ss
        )
    else:
        log(f"reuse composed={composed}")

    wav = work / "vocal_16k.wav"
    extract_audio_wav(composed, wav)
    asr_cues = transcribe_asr(wav, work, model_size=args.model_size)
    lyric_cues = align_lyrics_to_asr(lyric_lines, asr_cues)
    (work / "lyric_cues.json").write_text(
        json.dumps(
            [{"start": a, "end": b, "text": t} for a, b, t in lyric_cues],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    log(f"aligned lyric cues={len(lyric_cues)}")

    font_path, font_name = find_chinese_font()
    ass_path = work / "mv_subs.ass"
    write_mv_ass(
        ass_path=ass_path,
        font_name=font_name,
        song_title=args.title,
        artist=args.artist,
        lyric_cues=lyric_cues,
    )
    fonts_dir = _build_fontsdir(slug, _REPO, font_path) if font_path else None
    ok, _ = burn_ass_subtitles(
        in_video=composed,
        ass_path=ass_path,
        fonts_dir=fonts_dir,
        out_video=final_out,
    )
    if not ok or not final_out.is_file():
        print("ERROR: subtitle burn-in failed", file=sys.stderr)
        return 4

    log(f"OK final={final_out} dur={ffprobe_duration(final_out):.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
