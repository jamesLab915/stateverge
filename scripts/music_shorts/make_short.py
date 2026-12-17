#!/usr/bin/env python3
"""Build (and optionally upload) a vertical music Short from a rendered MV.

Pipeline:
  1. Detect the energy *climax* of the MV (``climax.detect_climax``).
  2. Cut a ``--duration`` (default 30s) window starting at the climax lead-in.
  3. Reframe 16:9 -> 9:16 (1080x1920) by center-crop fill (or blurred-pad).
  4. Burn one centred *emotional* caption (big text, translucent band, fade).
  5. Encode H.264 / 30fps CFR / AAC, then optionally upload to the SAME music
     channel as the source MV via the per-channel direct uploader.

Channels: ``music`` (StateVerge Music, EN), ``music_zh`` (Deep Sleep Sound, ZH),
``pd_classic`` (StateVerge Public Domain Classic, EN).

Examples::

    python3 scripts/music_shorts/make_short.py \\
      --mv /Volumes/SV_CACHE/renders/stateverge_music_mvs/fiona_sv_valley_of_trust_final.mp4 \\
      --channel music

    python3 scripts/music_shorts/make_short.py --mv <zh_final.mp4> --channel music_zh --upload
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from climax import detect_climax, detect_climax_topk  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.scripture_quotes import pick_scripture_caption, wrap_scripture_lines  # noqa: E402
if str(REPO / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO / "scripts"))
from ai.ai_titles import generate_title  # noqa: E402

VENV_PY = REPO / ".venv-youtube" / "bin" / "python3"
OUT_DIR = Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/music_shorts_deliverables")
WORK_ROOT = OUT_DIR / "_work"

try:
    from utils.footage_paths import mv_footage_root, shorts_footage_roots
except Exception:
    def mv_footage_root(*, verbose: bool = False) -> Path:  # type: ignore[misc]
        return Path("/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/ferry")

    def shorts_footage_roots(*, verbose: bool = False) -> list[Path]:  # type: ignore[misc]
        return [
            Path("/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/driving"),
            Path("/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/ferry"),
        ]

FERRY_DIR = mv_footage_root()
FOOTAGE_DIRS = shorts_footage_roots()

LEDGER_PATHS = {
    "music": Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/stateverge_music_channel_auto/ledger/mv_publish_ledger.json"),
    "music_zh": Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/stateverge_music_zh_channel_auto/ledger/mv_publish_ledger.json"),
    "pd_classic": Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/stateverge_public_domain_classic_channel_auto/ledger/mv_publish_ledger.json"),
}


def lookup_full_song_url(mv_path: Path, channel: str) -> str | None:
    """Find the already-published full-length MV's watch URL for this short's source.

    Matches by ``final_video`` path/name against the channel's publish ledger.
    Returns None if the ledger, entry, or video id isn't available yet.
    """
    ledger_path = LEDGER_PATHS.get(channel)
    if not ledger_path or not ledger_path.is_file():
        return None
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    entries = data.get("entries", {})
    mv_resolved = str(mv_path.resolve())
    mv_name = mv_path.name
    for entry in entries.values():
        final_video = entry.get("final_video") or ""
        if final_video == mv_resolved or Path(final_video).name == mv_name:
            video_id = entry.get("youtube_video_id")
            if video_id:
                return f"https://www.youtube.com/watch?v={video_id}"
    return None

W, H = 1080, 1920

FONT_LATIN_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
FONT_CJK_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
]

EN_QUOTES = [
    "Let this melody hold you for a moment",
    "Breathe. You are exactly where you need to be",
    "Some feelings only music can say",
    "Close your eyes and let it carry you",
    "Stay here a little longer",
    "This is your quiet moment for today",
    "Feel it before it fades",
    "A little peace, just for you",
]
ZH_QUOTES = [
    "让这段旋律 陪你一会儿",
    "闭上眼 把心交给这段声音",
    "有些情绪 只有音乐说得出口",
    "深呼吸 你已经做得很好了",
    "在这一刻 世界很安静",
    "慢一点 听听自己的心跳",
    "愿这段旋律 带走你的疲惫",
    "今晚 好好睡一觉",
]

CHANNELS = {
    "music": {
        "lang": "en",
        "brand": "StateVerge Music",
        "uploader": "youtube_upload_direct_music.py",
        "tags": "StateVerge,StateVerge Music,Original Music,AI Music,relaxing music,music short,Shorts",
        "quotes": EN_QUOTES,
        "use_scripture": True,
    },
    "music_zh": {
        "lang": "zh",
        "brand": "Deep Sleep Sound",
        "uploader": "youtube_upload_direct_music_zh.py",
        "tags": "StateVerge,Deep Sleep Sound,助眠音乐,放松音乐,华语音乐,深度睡眠,music short,Shorts",
        "quotes": ZH_QUOTES,
        "use_scripture": True,
    },
    "pd_classic": {
        "lang": "en",
        "brand": "StateVerge Public Domain Classic",
        "uploader": "youtube_upload_direct_public_domain_classic.py",
        "tags": "StateVerge,Public Domain,Classical Music,piano,relaxing classical,music short,Shorts",
        "quotes": EN_QUOTES,
        "use_scripture": True,
    },
}

APO = "\u2019"


def _tool(name: str) -> str:
    if name == "ffmpeg":
        return os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
    if name == "ffprobe":
        return os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"
    return shutil.which(name) or name


def _first_existing(paths: list[str]) -> str:
    for p in paths:
        if Path(p).is_file():
            return p
    return paths[0]


def humanize_title(stem: str, lang: str) -> str:
    s = stem
    for suf in ("_final", "_subtitled", "_composed"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    # MV renders carry an 8-hex audio_key tail to keep same-titled songs apart;
    # it is a file-naming detail and must never reach a public title.
    s = re.sub(r"_[0-9a-f]{8}$", "", s)
    if lang == "en":
        for pre in ("james_sv_", "fiona_sv_", "stateverge_"):
            if s.startswith(pre):
                s = s[len(pre):]
        return s.replace("_", " ").strip().title()
    # zh stems usually carry artist prefix in latin, strip it; keep CJK body
    for pre in ("james_sv_", "fiona_sv_", "stateverge_"):
        if s.startswith(pre):
            s = s[len(pre):]
    return s.replace("_", " ").strip()


def resolve_clean_source(mv: Path) -> tuple[Path, str]:
    """Prefer the subtitle-free ``_composed`` sibling so the Short carries only
    our single emotional caption (not the MV's burned lyrics)."""
    stem = mv.stem
    for suf in ("_final", "_subtitled"):
        if stem.endswith(suf):
            cand = mv.with_name(stem[: -len(suf)] + "_composed" + mv.suffix)
            if cand.is_file():
                return cand, f"using clean source: {cand.name}"
    return mv, ""


def probe(path: Path) -> dict:
    ffprobe = _tool("ffprobe")
    r = subprocess.run(
        [ffprobe, "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(r.stdout)


def wrap_caption(text: str, lang: str) -> list[str]:
    if lang == "zh":
        # wrap by character count (no spaces in CJK)
        max_chars = 9
        lines, cur = [], ""
        for ch in text:
            if ch == " " and len(cur) >= max_chars:
                lines.append(cur.strip())
                cur = ""
                continue
            cur += ch
            if len(cur) >= max_chars and ch == " ":
                lines.append(cur.strip())
                cur = ""
        if cur.strip():
            lines.append(cur.strip())
        return [ln for ln in lines if ln][:3]
    wrapped = textwrap.wrap(text, width=20)
    return wrapped[:3]


def _alpha_fade(dur: float, fin: float = 0.8, fout: float = 1.2) -> str:
    a = f"if(lt(t,{fin}),t/{fin},if(lt(t,{dur - fout}),1,max(0,({dur}-t)/{fout})))"
    return f"alpha='{a}'"


def probe_duration(path: Path) -> float:
    ffprobe = _tool("ffprobe")
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        )
        return float((r.stdout or "0").strip() or 0.0)
    except (subprocess.CalledProcessError, ValueError):
        return 0.0


def pick_ferry_clip(dur: float, rng: random.Random, *, max_probe: int = 80) -> tuple[Path, float, float]:
    """Pick a random clean driving/ferry clip long enough to cover ``dur`` seconds."""
    clips: list[Path] = []
    for root in FOOTAGE_DIRS:
        for ext in ("*.MOV", "*.mov", "*.mp4", "*.MP4"):
            clips += [p for p in root.glob(ext) if not p.name.startswith("._")]
    rng.shuffle(clips)
    tried = 0
    for p in clips:
        if tried >= max_probe:
            break
        tried += 1
        d = probe_duration(p)
        if d >= dur + 2.0:
            start = rng.uniform(0.5, max(0.5, d - dur - 0.5))
            return p, round(start, 2), round(d, 2)
    raise RuntimeError("no driving/ferry clip long enough for the requested duration")


def build_filter(work: Path, lines: list[str], lang: str, dur: float, fill: str,
                 audio_input: int = 0) -> Path:
    font = _first_existing(FONT_CJK_CANDIDATES if lang == "zh" else FONT_LATIN_CANDIDATES)
    fontsize = 66 if lang == "zh" else 60
    line_gap = int(fontsize * 1.55)
    n = len(lines)
    block_h = line_gap * (n - 1)
    center_y = int(H * 0.30)
    top_y = center_y - block_h // 2
    pad = 44
    box_y = top_y - pad
    box_h = block_h + fontsize + 2 * pad

    if fill == "blur":
        base = (
            "[0:v]split=2[bg][fg];"
            f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},boxblur=24:2[bgb];"
            f"[fg]fps=30,scale={W}:-2[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1[base]"
        )
        head = base + ";[base]"
    else:  # crop fill
        head = (
            f"[0:v]fps=30,scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},setsar=1,"
        )

    parts = []
    # translucent band
    parts.append(
        f"drawbox=x=0:y={box_y}:w=iw:h={box_h}:color=black@0.45:t=fill"
    )
    afade = _alpha_fade(dur)
    for i, ln in enumerate(lines):
        safe = ln.replace("'", APO).replace(":", "\\:")
        y = top_y + i * line_gap
        parts.append(
            f"drawtext=fontfile='{font}':text='{safe}':fontsize={fontsize}:"
            f"fontcolor=white:borderw=3:bordercolor=black@0.65:"
            f"shadowcolor=black@0.6:shadowx=2:shadowy=2:"
            f"x=(w-text_w)/2:y={y}:{afade}"
        )

    if fill == "blur":
        graph = head + ",".join(parts) + "[vout]"
    else:
        graph = head + ",".join(parts) + "[vout]"
    graph += (f";[{audio_input}:a]afade=t=in:d=1.0,"
              f"afade=t=out:st={max(0.1, dur - 1.5)}:d=1.5[aout]")

    fp = work / "filter.txt"
    fp.write_text(graph, encoding="utf-8")
    return fp


def encode_short(inputs: list[tuple[Path, float, float]], out: Path,
                 filter_file: Path) -> int:
    """``inputs`` is a list of (path, ss, dur). First input feeds [0:v]; the
    audio input index is baked into the filter (see ``build_filter``)."""
    ffmpeg = _tool("ffmpeg")
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-stats",
           "-hwaccel", "videotoolbox"]
    for path, ss, t in inputs:
        cmd += ["-ss", f"{ss:.2f}", "-t", f"{t:.2f}", "-i", str(path)]
    cmd += [
        "-filter_complex_script", str(filter_file),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "h264_videotoolbox", "-b:v", "12M", "-r", "30",
        "-fps_mode", "cfr", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out),
    ]
    return subprocess.call(cmd)


def upload(channel: str, out: Path, title: str, desc: str, tags: str,
           privacy: str, dry_run: bool, publish_at: str = "") -> int:
    cfg = CHANNELS[channel]
    uploader = REPO / "scripts" / "nyc_auto" / cfg["uploader"]
    py = str(VENV_PY) if VENV_PY.is_file() else sys.executable
    # Scheduled publish must upload as private; YouTube flips it public at publishAt.
    if publish_at:
        privacy = "private"
    cmd = [
        py, str(uploader),
        "--video", str(out),
        "--title", title,
        "--description", desc,
        "--tags", tags,
        "--privacy", privacy,
    ]
    if publish_at:
        cmd += ["--publish-at", publish_at]
    if dry_run:
        cmd.append("--dry-run")
    print("=== upload:", " ".join(cmd[:3]), "...", flush=True)
    return subprocess.call(cmd)


def produce_short(
    mv: Path,
    channel: str,
    *,
    duration: float = 30.0,
    quote: str = "",
    title: str = "",
    fill: str = "crop",
    out: Path | None = None,
    seed: int | None = None,
    prefer_composed: bool = True,
    variant: int = 0,
    source_mode: str = "auto",
    verbose: bool = True,
) -> dict:
    """Build one vertical Short and return its metadata dict (no upload).

    ``variant`` (>=0) selects which energy window + which caption to use, so a
    single MV can yield several distinct Shorts.

    ``source_mode``:
      - ``auto``    : use the clean ``_composed`` MV if available; otherwise fall
                      back to clean **ferry** footage (audio still from the song).
      - ``composed``: force the MV (composed if available) for both audio+video.
      - ``ferry``   : always take visuals from the ferry library, audio from song.
    """
    mv = Path(mv).expanduser().resolve()
    if not mv.is_file():
        raise FileNotFoundError(str(mv))
    cfg = CHANNELS[channel]
    lang = cfg["lang"]
    rng = random.Random(
        (seed if seed is not None else hash(mv.stem) & 0xFFFFFFFF) + variant * 7919
    )

    # Resolve the AUDIO source (the song). Prefer clean composed for audio too.
    audio_src = mv
    note = ""
    if prefer_composed or source_mode in ("auto", "composed"):
        audio_src, note = resolve_clean_source(mv)
        if note and verbose:
            print(note, flush=True)

    # Decide visual source: ferry fallback when no clean composed exists.
    has_clean = bool(note) or mv.stem.endswith("_composed")
    use_ferry = source_mode == "ferry" or (source_mode == "auto" and not has_clean)

    # 1. climax (on the song audio; variant selects the window among top-k)
    if variant > 0:
        windows = detect_climax_topk(audio_src, duration, k=variant + 1)
        clx = windows[min(variant, len(windows) - 1)]
    else:
        clx = detect_climax(audio_src, duration)
    dur = min(duration, max(5.0, clx.total - clx.start))
    if verbose:
        print(f"climax[v{variant}]: start={clx.start}s peak={clx.peak}s "
              f"total={clx.total}s method={clx.method} ferry={use_ferry}", flush=True)

    # 2. caption
    if quote.strip():
        chosen_quote = quote.strip()
        lines = wrap_caption(chosen_quote, lang)
    elif cfg.get("use_scripture"):
        scr = pick_scripture_caption(
            seed_key=mv.stem, variant=variant, lang=lang,
        )
        chosen_quote = scr["caption"]
        lines = wrap_scripture_lines(scr["verse"], scr["reference"], lang=lang)
    else:
        qpool = cfg["quotes"]
        chosen_quote = qpool[(rng.randrange(len(qpool)) + variant) % len(qpool)]
        lines = wrap_caption(chosen_quote, lang)
    if verbose:
        print(f"caption: {chosen_quote!r} -> {lines}", flush=True)

    # 3. paths
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    work = WORK_ROOT / f"{mv.stem}_v{variant}"
    work.mkdir(parents=True, exist_ok=True)
    suffix = "_short" if variant == 0 else f"_short_v{variant}"
    out_path = (Path(out).expanduser().resolve() if out
                else OUT_DIR / f"{mv.stem}{suffix}.mp4")

    # 4. filter + encode
    visual_src = ""
    if use_ferry:
        ferry, ferry_start, _fdur = pick_ferry_clip(dur, rng)
        visual_src = ferry.name
        if verbose:
            print(f"ferry visual: {ferry.name} @ {ferry_start}s", flush=True)
        ff = build_filter(work, lines, lang, dur, fill, audio_input=1)
        inputs = [(ferry, ferry_start, dur), (audio_src, clx.start, dur)]
    else:
        ff = build_filter(work, lines, lang, dur, fill, audio_input=0)
        inputs = [(audio_src, clx.start, dur)]
    rc = encode_short(inputs, out_path, ff)
    if rc != 0 or not out_path.is_file():
        raise RuntimeError(f"encode failed rc={rc}")
    info = probe(out_path)
    vdur = float(info.get("format", {}).get("duration") or 0)

    # 5. title / description
    human = humanize_title(mv.stem, lang)
    if title:
        final_title = title
    else:
        # Owner rule: every title is written by OpenAI; no template fallback (raises TitleGenerationError).
        final_title = generate_title(
            "short_zh" if lang == "zh" else "short_en",
            {"song_title": human, "bible_verse_on_screen": chosen_quote, "channel": cfg["brand"]},
            must_include=[human, "#Shorts"],
        )
    full_song_url = lookup_full_song_url(mv, channel)
    if lang == "zh":
        if full_song_url:
            desc = f"{chosen_quote}\n\n{cfg['brand']} · 完整版：{full_song_url}\n#Shorts #助眠音乐 #放松"
        else:
            desc = f"{chosen_quote}\n\n{cfg['brand']} · 完整版请见频道主页。\n#Shorts #助眠音乐 #放松"
    else:
        if full_song_url:
            desc = f"{chosen_quote}\n\n{cfg['brand']} — full song: {full_song_url}\n#Shorts #music #relax"
        else:
            desc = f"{chosen_quote}\n\n{cfg['brand']} — full track on our channel.\n#Shorts #music #relax"

    return {
        "out": str(out_path),
        "audio_src": str(audio_src),
        "visual_src": visual_src or str(audio_src),
        "used_ferry": use_ferry,
        "mv_stem": mv.stem,
        "channel": channel,
        "variant": variant,
        "title": final_title,
        "description": desc,
        "tags": cfg["tags"],
        "caption": chosen_quote,
        "climax_start": clx.start,
        "duration": round(vdur, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mv", type=Path, required=True, help="Rendered landscape MV mp4.")
    ap.add_argument("--channel", choices=sorted(CHANNELS), required=True)
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--quote", default="", help="Emotional caption (overrides auto pick).")
    ap.add_argument("--title", default="", help="YouTube title (overrides auto).")
    ap.add_argument("--fill", choices=("crop", "blur"), default="crop")
    ap.add_argument("--variant", type=int, default=0,
                    help="0=top climax; >0 picks the Nth energy window + rotated caption.")
    ap.add_argument("--source-mode", choices=("auto", "composed", "ferry"), default="auto",
                    help="auto=composed MV else ferry footage; ferry=force clean ferry visuals.")
    ap.add_argument("--no-prefer-composed", action="store_true",
                    help="Do not auto-swap to the subtitle-free _composed source.")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="unlisted")
    ap.add_argument("--publish-at", default="", help="ISO8601 UTC to schedule publish (forces private).")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    try:
        meta = produce_short(
            args.mv, args.channel,
            duration=args.duration, quote=args.quote, title=args.title,
            fill=args.fill, out=args.out, seed=args.seed,
            prefer_composed=not args.no_prefer_composed, variant=args.variant,
            source_mode=args.source_mode,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"SHORT_OK out={meta['out']} dur={meta['duration']}s", flush=True)
    print(json.dumps({k: meta[k] for k in
                      ("out", "channel", "title", "climax_start", "duration", "caption")},
                     ensure_ascii=False, indent=2))

    if args.upload:
        return upload(args.channel, Path(meta["out"]), meta["title"], meta["description"],
                      meta["tags"], args.privacy, args.dry_run, args.publish_at)
    print("(not uploaded; pass --upload to publish)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
