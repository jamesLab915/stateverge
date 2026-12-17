#!/usr/bin/env python3
"""Standalone "raw library" Shorts (pipeline D).

Builds vertical Shorts directly from the large *raw* Suno song libraries paired
with clean **ferry / driving** footage — no rendered MV required. Each Short:

  1. detects the energy climax of a *fresh* raw song (never reused, ledger-tracked),
  2. cuts a clean footage slice (audio stripped) for the visual,
  3. burns one emotional caption,
  4. uploads PRIVATE with a staggered ``publishAt`` (auto-public later),
  5. **deletes the local file immediately after a successful upload** so the
     backlog never occupies disk long-term.

Designed to be run during idle time to pre-schedule several days at once::

    # schedule 5/day for 3 days on both channels (real upload + auto-delete):
    python3 scripts/music_shorts/raw_shorts.py --per-day 5 --days 3 --upload

    # preview only:
    python3 scripts/music_shorts/raw_shorts.py --per-day 2 --days 1 --plan-only

Library -> channel mapping:
  * sleep  (Deep Focus Lab)   <- worship_leader_atmosphere + workship + faith
  * music  (StateVerge Music) <- neo_soul_chill_rnb (diverse + v1)
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import make_short as ms  # noqa: E402
from climax import detect_climax  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.scripture_quotes import pick_scripture_caption, wrap_scripture_lines  # noqa: E402

VENV_PY = REPO / ".venv-youtube" / "bin" / "python3"
SUNO = Path("/Volumes/Stateverge/MUSIC_LIBRARY/MASTER_IMPORT/FROM_4TB_SSD_1/suno")
OUT_DIR = Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/raw_shorts_deliverables")
WORK_ROOT = OUT_DIR / "_work"
LEDGER = REPO / "data" / "music_shorts" / "raw_shorts_ledger.json"

try:
    from utils.footage_paths import shorts_footage_roots
except Exception:
    def shorts_footage_roots(*, verbose: bool = False) -> list[Path]:  # type: ignore[misc]
        return [
            Path("/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/driving"),
            Path("/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/ferry"),
        ]

FOOTAGE_LIBS = shorts_footage_roots()

RELAX_QUOTES = [
    "Let everything slow down for a while",
    "Breathe in. Breathe out. You are safe here",
    "Rest now. You have done enough today",
    "Let this calm carry you into sleep",
    "Quiet your mind, one breath at a time",
    "Peace is here, whenever you need it",
    "Let the noise of the day fade away",
    "You are allowed to simply rest",
    "Stay in this stillness a little longer",
    "Soft light, slow breath, quiet heart",
]
CHILL_QUOTES = [
    "Some nights just need a slow song",
    "Let the mood take over for a minute",
    "This is your late-night vibe",
    "Slow down and feel every note",
    "A little soul for your evening",
    "Press play and just drift",
    "The kind of song you feel, not just hear",
    "Smooth, slow, and just for tonight",
    "Let this groove hold you a while",
    "Turn the lights low and stay a while",
]

RAW_CHANNELS = {
    "sleep": {
        "lang": "en",
        "brand": "Deep Focus Lab",
        "uploader": "youtube_upload_direct_sleep_shorts.py",
        "song_libs": ["worship_leader_atmosphere", "workship", "faith_encouragement_audition"],
        "tags": ("relaxing music,sleep music,deep sleep,ambient music,worship instrumental,"
                 "calm music,meditation,study music,focus music,relax,Shorts"),
        "quotes": RELAX_QUOTES,
        "use_scripture": True,
    },
    "music": {
        "lang": "en",
        "brand": "StateVerge Music",
        "uploader": "youtube_upload_direct_music.py",
        "song_libs": ["neo_soul_chill_rnb_diverse", "neo_soul_chill_rnb_v1_same_prompt_20250605"],
        "tags": ("chill rnb,neo soul,chill music,rnb,lofi soul,relaxing music,late night music,"
                 "StateVerge Music,Shorts"),
        "quotes": CHILL_QUOTES,
        "use_scripture": True,
    },
}

AUDIO_EXTS = ("*.mp3", "*.wav", "*.m4a", "*.flac")


def discover_songs(channel: str) -> list[Path]:
    songs: list[Path] = []
    for lib in RAW_CHANNELS[channel]["song_libs"]:
        d = SUNO / lib
        if not d.is_dir():
            continue
        for ext in AUDIO_EXTS:
            songs += [p for p in d.glob(ext) if not p.name.startswith("._")]
    return sorted(songs)


def pick_footage(dur: float, rng: random.Random, *, max_probe: int = 80) -> tuple[Path, float]:
    clips: list[Path] = []
    for d in FOOTAGE_LIBS:
        if not d.is_dir():
            continue
        for ext in ("*.MOV", "*.mov", "*.mp4", "*.MP4"):
            clips += [p for p in d.glob(ext) if not p.name.startswith("._")]
    rng.shuffle(clips)
    tried = 0
    for p in clips:
        if tried >= max_probe:
            break
        tried += 1
        d = ms.probe_duration(p)
        if d >= dur + 2.0:
            start = rng.uniform(0.5, max(0.5, d - dur - 0.5))
            return p, round(start, 2)
    raise RuntimeError("no footage clip long enough")


def humanize_song(stem: str) -> str:
    s = stem
    for pre in ("worship_leader_atmosphere_", "workship_", "faith_encouragement_audition_",
                "neo_soul_chill_rnb_diverse_", "neo_soul_chill_rnb_v1_same_prompt_20250605_"):
        if s.startswith(pre):
            s = s[len(pre):]
    return s.replace("_", " ").strip().title() or "Untitled"


def load_ledger() -> dict:
    if LEDGER.is_file():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"used": {}, "produced": []}


def save_ledger(led: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")


def publish_slots(n: int, date: datetime, start_hour_utc: int, gap_min: int) -> list[str]:
    base = date.replace(hour=start_hour_utc, minute=0, second=0,
                        microsecond=0, tzinfo=timezone.utc)
    return [(base + timedelta(minutes=gap_min * i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for i in range(n)]


def produce(channel: str, song: Path, rng: random.Random, idx: int,
            duration: float, *, verbose: bool = True) -> dict:
    cfg = RAW_CHANNELS[channel]
    lang = cfg["lang"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    clx = detect_climax(song, duration)
    dur = min(duration, max(5.0, clx.total - clx.start))
    footage, fstart = pick_footage(dur, rng)
    if cfg.get("use_scripture"):
        scr = pick_scripture_caption(seed_key=song.stem, variant=idx, lang=lang)
        quote = scr["caption"]
        lines = wrap_scripture_lines(scr["verse"], scr["reference"], lang=lang)
    else:
        quote = cfg["quotes"][(rng.randrange(len(cfg["quotes"])) + idx) % len(cfg["quotes"])]
        lines = ms.wrap_caption(quote, lang)
    if verbose:
        print(f"  song={song.name} climax={clx.start}s footage={footage.name}@{fstart}s", flush=True)
        print(f"  quote={quote!r}", flush=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    work = WORK_ROOT / f"{channel}_{song.stem}_{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"raw_{channel}_{song.stem}_{stamp}.mp4"

    ff = ms.build_filter(work, lines, lang, dur, "crop", audio_input=1)
    rc = ms.encode_short([(footage, fstart, dur), (song, clx.start, dur)], out_path, ff)
    if rc != 0 or not out_path.is_file():
        shutil.rmtree(work, ignore_errors=True)
        raise RuntimeError(f"encode failed rc={rc}")
    shutil.rmtree(work, ignore_errors=True)

    human = humanize_song(song.stem)
    title = f"{human} | {cfg['brand']} #Shorts"
    if len(title) > 100:
        title = title[:97] + "..."
    desc = f"{quote}\n\n{cfg['brand']}\n#Shorts #music #relax"
    return {
        "out": str(out_path), "song": str(song), "footage": footage.name,
        "channel": channel, "quote": quote, "title": title, "description": desc,
        "tags": cfg["tags"], "duration": round(dur, 1),
    }


def upload(channel: str, out: Path, title: str, desc: str, tags: str,
           publish_at: str, dry_run: bool) -> int:
    uploader = REPO / "scripts" / "nyc_auto" / RAW_CHANNELS[channel]["uploader"]
    py = str(VENV_PY) if VENV_PY.is_file() else sys.executable
    cmd = [py, str(uploader), "--video", str(out), "--title", title,
           "--description", desc, "--tags", tags, "--privacy", "private"]
    if publish_at:
        cmd += ["--publish-at", publish_at]
    if dry_run:
        cmd.append("--dry-run")
    return subprocess.call(cmd)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channels", nargs="*", default=sorted(RAW_CHANNELS),
                    choices=sorted(RAW_CHANNELS))
    ap.add_argument("--per-day", type=int, default=5, help="Shorts per channel per day.")
    ap.add_argument("--days", type=int, default=1, help="How many days ahead to schedule.")
    ap.add_argument("--date", default="",
                    help="First publish date YYYY-MM-DD (UTC); default = tomorrow.")
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--start-hour-utc", type=int, default=13)
    ap.add_argument("--gap-min", type=int, default=50)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep", action="store_true", help="Do NOT delete local files after upload.")
    ap.add_argument("--plan-only", action="store_true")
    args = ap.parse_args()

    seed = args.seed if args.seed is not None else int(datetime.now().strftime("%Y%m%d%H%M%S"))
    rng = random.Random(seed)
    led = load_ledger()
    used = led.setdefault("used", {})

    # Reserve fresh songs per channel for the whole run (days * per_day each).
    need = args.days * args.per_day
    plan: dict[str, list[Path]] = {}
    for ch in args.channels:
        all_songs = discover_songs(ch)
        used_set = set(used.get(ch, []))
        fresh = [s for s in all_songs if str(s) not in used_set]
        rng.shuffle(fresh)
        if len(fresh) < need:
            print(f"WARN[{ch}]: only {len(fresh)} fresh songs left (< {need} needed); "
                  f"will schedule what is available.", flush=True)
        plan[ch] = fresh[:need]

    # Build per-day schedule with publish slots.
    if args.date:
        base_day = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    else:
        base_day = datetime.now(timezone.utc) + timedelta(days=1)
    print("=== raw shorts plan ===")
    for ch in args.channels:
        print(f"  [{ch}] fresh reserved: {len(plan[ch])} (need {need})")
    if args.plan_only:
        for di in range(args.days):
            day = base_day + timedelta(days=di)
            for ch in args.channels:
                slots = publish_slots(args.per_day, day, args.start_hour_utc, args.gap_min)
                chunk = plan[ch][di * args.per_day:(di + 1) * args.per_day]
                for s, when in zip(chunk, slots):
                    print(f"  {when}  [{ch}] {s.name}")
        return 0

    ok = 0
    for di in range(args.days):
        day = base_day + timedelta(days=di)
        for ch in args.channels:
            slots = publish_slots(args.per_day, day, args.start_hour_utc, args.gap_min)
            chunk = plan[ch][di * args.per_day:(di + 1) * args.per_day]
            for song, when in zip(chunk, slots):
                print(f"\n--- [{ch}] {song.name} -> publishAt={when} ---", flush=True)
                try:
                    meta = produce(ch, song, rng, ok, args.duration)
                except (RuntimeError, FileNotFoundError) as exc:
                    print(f"SKIP: {exc}", file=sys.stderr)
                    continue
                print(f"SHORT_OK {meta['out']}")
                uploaded = False
                if args.upload:
                    rc = upload(ch, Path(meta["out"]), meta["title"], meta["description"],
                                meta["tags"], when, args.dry_run)
                    uploaded = (rc == 0 and not args.dry_run)
                    if rc != 0:
                        print(f"WARN upload rc={rc}", file=sys.stderr)
                # Mark song consumed + delete local on a real successful upload.
                if uploaded:
                    used.setdefault(ch, []).append(str(song))
                    led.setdefault("produced", []).append(
                        {"channel": ch, "song": str(song), "footage": meta["footage"],
                         "title": meta["title"], "quote": meta["quote"],
                         "publish_at": when,
                         "built_at": datetime.now(timezone.utc).isoformat()})
                    if not args.keep:
                        try:
                            Path(meta["out"]).unlink(missing_ok=True)
                            print(f"deleted local: {Path(meta['out']).name}")
                        except OSError as exc:
                            print(f"WARN delete failed: {exc}", file=sys.stderr)
                save_ledger(led)
                ok += 1

    print(f"\n=== done: {ok} raw shorts processed ===")
    print(f"ledger: {LEDGER}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
