#!/usr/bin/env python3
"""Build (and optionally upload) eye-catching vertical NYC Shorts.

Optimised for click-through: each Short is a 9:16 crop from the **same DJI
material pool as NYC long daily** (``DJI_素材库``), with a bold hook caption
burned near the top. Original ambient audio is kept and loudness-normalised.

Examples::

    # one short from the DJI pool, just build:
    python3 scripts/nyc_auto/nyc_hook_short.py

    # build 5 and dry-run upload to the NYC channel:
    python3 scripts/nyc_auto/nyc_hook_short.py --count 5 --upload --dry-run

    # real, scheduled across tomorrow:
    python3 scripts/nyc_auto/nyc_hook_short.py --count 10 --upload --schedule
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
from datetime import datetime, timedelta, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

REPO = Path(__file__).resolve().parents[2]
VENV_PY = REPO / ".venv-youtube" / "bin" / "python3"
UPLOADER = _HERE / "youtube_upload_direct_nyc_shorts.py"
OUT_DIR = Path("/Volumes/SV_CACHE/nyc_hook_shorts_deliverables")
WORK_ROOT = OUT_DIR / "_work"
LEDGER = REPO / "data" / "nyc_shorts" / "hook_shorts_ledger.json"

# Same source pool as NYC long daily (recursive under each root).
LIBS = {
    "dji_nas": Path("/Volumes/Stateverge/DJI_素材库"),
    "dji_cache": Path("/Volumes/SV_CACHE/DJI_素材库"),
    "dji_backup": Path("/Volumes/SV_BACKUP/DJI_素材库"),
}
_DJI_PATH_MARKERS = ("/DJI_素材库/", "/DJI_", "DJI_素材库")

W, H = 1080, 1920
APO = "\u2019"

FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"

# On-screen hooks (CTR on first frame). Keep short & curiosity-led.
HOOKS = [
    ("POV: you're driving through New York City", "Real NYC roads"),
    ("Most people never see this side of NYC", "New York City"),
    ("This is what New York feels like from the road", "NYC drive"),
    ("Tell me this isn't the greatest city on earth", "New York City"),
    ("The view New Yorkers take for granted", "NYC"),
    ("Save this for your New York trip", "New York City"),
    ("What a normal commute looks like in NYC", "Real NYC"),
    ("New York hits different from behind the wheel", "NYC drive"),
    ("Riding past the Manhattan skyline", "Manhattan"),
    ("You won't believe this is just a regular day in NYC", "New York City"),
    ("60 seconds in New York City", "NYC, raw & real"),
    ("Night drive through Manhattan", "NYC after dark"),
    ("The side of New York tourists never find", "Hidden NYC"),
    ("Just another golden hour in New York", "New York City"),
    ("This is why I love driving in NYC", "Real NYC roads"),
]

# YouTube titles: searchable keywords up front, #Shorts at end (browse + Shorts shelf).
YT_TITLE_TEMPLATES = [
    "POV NYC Night Drive #Shorts",
    "Relaxing Manhattan Drive POV #Shorts",
    "NYC City Drive — Real Streets #Shorts",
    "POV: Driving Through New York City #Shorts",
    "Calm NYC Evening Drive #Shorts",
    "New York Night Streets POV #Shorts",
    "Real NYC Commute Drive #Shorts",
    "Manhattan Drive Ambience POV #Shorts",
    "Rainy NYC Drive POV #Shorts",
    "Golden Hour NYC Drive #Shorts",
    "POV New York City Streets #Shorts",
    "Quiet NYC Night Drive #Shorts",
]

NYC_TAGS = (
    "NYC,New York City,NYC drive,New York,Manhattan,Brooklyn,NYC Shorts,"
    "driving NYC,city drive,POV drive,relaxing NYC,Shorts"
)


def _tool(name: str) -> str:
    if name == "ffmpeg":
        return os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
    if name == "ffprobe":
        return os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"
    return shutil.which(name) or name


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


def has_audio(path: Path) -> bool:
    ffprobe = _tool("ffprobe")
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
             "stream=index", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        )
        return bool((r.stdout or "").strip())
    except subprocess.CalledProcessError:
        return False


def _is_dji_pool_path(path: Path | str) -> bool:
    s = str(path)
    return any(m in s for m in _DJI_PATH_MARKERS) or s.startswith("/Volumes/SV_CACHE/DJI") or s.startswith(
        "/Volumes/SV_BACKUP/DJI"
    )


def _pick_window_start(path: Path, dur_clip: float, src_dur: float, rng: random.Random) -> tuple[float, dict]:
    """Prefer highlight/window ranker; fail-open to random."""
    try:
        from clip_window_ranker import pick_best_window

        start, meta = pick_best_window(path, dur_clip, repo=REPO, rng=rng)
        return float(start), meta if isinstance(meta, dict) else {"reason": "ranker"}
    except Exception:
        start = rng.uniform(0.5, max(0.5, src_dur - dur_clip - 0.5))
        return round(start, 2), {"reason": "random_fallback", "score": 0.2}


def _pick_from_value_queue(dur: float, rng: random.Random) -> tuple[Path, float, str, dict] | None:
    """Prefer driving_value shorts queue (DJI-only), fail-open."""
    qpath = Path("/Users/ziweizhang/StateVerge/data/driving_value/recommended_shorts_queue.json")
    try:
        data = json.loads(qpath.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        return None
    dji_items = [it for it in items if _is_dji_pool_path(str(it.get("path") or ""))]
    band = (dji_items or items)[:40]
    rng.shuffle(band)
    for it in band:
        p = Path(str(it.get("path") or ""))
        if not p.is_file():
            continue
        if not _is_dji_pool_path(p):
            continue
        dd = probe_duration(p)
        if dd >= dur + 2.0:
            start, wmeta = _pick_window_start(p, dur, dd, rng)
            pool = str(it.get("pool") or "dji")
            wmeta = {**wmeta, "pick_score": it.get("score")}
            return p, round(start, 2), pool, wmeta
    return None


def _iter_lib_videos(root: Path):
    """Recursive video scan (DJI trees are nested under SD_Card/DCIM/…)."""
    if not root.is_dir():
        return
    for p in root.rglob("*"):
        try:
            if not p.is_file():
                continue
        except OSError:
            continue
        if p.name.startswith(".") or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in {".mov", ".mp4", ".m4v"}:
            continue
        if p.suffix.lower() == ".lrf":
            continue
        yield p


def pick_clip(libs: list[str], dur: float, rng: random.Random,
              *, max_probe: int = 80) -> tuple[Path, float, str, dict]:
    ranked = _pick_from_value_queue(dur, rng)
    if ranked is not None:
        return ranked
    clips: list[tuple[Path, str]] = []
    for name in libs:
        d = LIBS.get(name)
        if not d or not d.is_dir():
            continue
        clips += [(p, name) for p in _iter_lib_videos(d)]
    rng.shuffle(clips)
    tried = 0
    for p, name in clips:
        if tried >= max_probe:
            break
        tried += 1
        dd = probe_duration(p)
        if dd >= dur + 2.0:
            start, wmeta = _pick_window_start(p, dur, dd, rng)
            return p, round(start, 2), name, wmeta
    raise RuntimeError("no clip long enough in selected libraries")


def _alpha_fade(dur: float, fin: float = 0.5, fout: float = 0.8) -> str:
    a = f"if(lt(t,{fin}),t/{fin},if(lt(t,{dur - fout}),1,max(0,({dur}-t)/{fout})))"
    return f"alpha='{a}'"


def _wrap(text: str, width: int) -> list[str]:
    import textwrap
    return textwrap.wrap(text, width=width)[:3]


def build_filter(work: Path, hook: str, tag: str, dur: float,
                 keep_audio: bool) -> Path:
    hook_lines = _wrap(hook, 18)
    hook_fs = 72
    tag_fs = 40
    line_gap = int(hook_fs * 1.18)
    n = len(hook_lines)
    block_h = line_gap * (n - 1)
    top_y = int(H * 0.13)
    pad = 40
    box_y = top_y - pad
    box_h = block_h + hook_fs + tag_fs + int(tag_fs * 0.9) + 2 * pad

    parts = [
        f"[0:v]fps=30,scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},setsar=1,"
        f"drawbox=x=0:y={box_y}:w=iw:h={box_h}:color=black@0.42:t=fill"
    ]
    afade = _alpha_fade(dur)
    for i, ln in enumerate(hook_lines):
        safe = ln.replace("'", APO).replace(":", "\\:")
        y = top_y + i * line_gap
        parts.append(
            f"drawtext=fontfile='{FONT_BOLD}':text='{safe}':fontsize={hook_fs}:"
            f"fontcolor=white:borderw=4:bordercolor=black@0.7:"
            f"shadowcolor=black@0.6:shadowx=2:shadowy=2:"
            f"x=(w-text_w)/2:y={y}:{afade}"
        )
    if tag:
        tsafe = tag.replace("'", APO).replace(":", "\\:")
        ty = top_y + (n - 1) * line_gap + int(hook_fs * 1.25)
        parts.append(
            f"drawtext=fontfile='{FONT_REG}':text='{tsafe}':fontsize={tag_fs}:"
            f"fontcolor=0xFFD24A:borderw=3:bordercolor=black@0.7:"
            f"x=(w-text_w)/2:y={ty}:{afade}"
        )

    graph = ",".join(parts) + "[vout]"
    if keep_audio:
        graph += (";[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,"
                  f"afade=t=in:d=0.4,afade=t=out:st={max(0.1, dur - 0.8)}:d=0.8[aout]")
    fp = work / "filter.txt"
    fp.write_text(graph, encoding="utf-8")
    return fp


def encode(src: Path, out: Path, ss: float, dur: float, filter_file: Path,
           keep_audio: bool) -> int:
    ffmpeg = _tool("ffmpeg")
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-stats",
           "-hwaccel", "videotoolbox",
           "-ss", f"{ss:.2f}", "-t", f"{dur:.2f}", "-i", str(src),
           "-filter_complex_script", str(filter_file),
           "-map", "[vout]"]
    if keep_audio:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "h264_videotoolbox", "-b:v", "12M", "-r", "30",
            "-fps_mode", "cfr", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out)]
    return subprocess.call(cmd)


def produce(libs: list[str], dur: float, rng: random.Random, idx: int,
            *, hook: str = "", tag: str = "", verbose: bool = True) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    src, ss, lib, wmeta = pick_clip(libs, dur, rng)
    keep_audio = has_audio(src)
    if not hook:
        hook, tag = HOOKS[(rng.randrange(len(HOOKS)) + idx) % len(HOOKS)]
    if verbose:
        print(
            f"clip[{lib}]: {src.name} @ {ss}s  audio={keep_audio}  "
            f"window={wmeta.get('reason')} score={wmeta.get('score')}",
            flush=True,
        )
        print(f"hook: {hook!r}  tag: {tag!r}", flush=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    work = WORK_ROOT / f"{src.stem}_{idx}_{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"nyc_hook_{src.stem}_{idx}_{stamp}.mp4"

    ff = build_filter(work, hook, tag, dur, keep_audio)
    rc = encode(src, out_path, ss, dur, ff, keep_audio)
    if rc != 0 or not out_path.is_file():
        raise RuntimeError(f"encode failed rc={rc}")

    # Separate YouTube title (SEO) from on-screen hook (CTR)
    title = YT_TITLE_TEMPLATES[(rng.randrange(len(YT_TITLE_TEMPLATES)) + idx) % len(YT_TITLE_TEMPLATES)]
    # Light weather/time boost from source filename when obvious
    blob = src.name.lower()
    if any(k in blob for k in ("rain", "wet")) and "Rainy" not in title:
        title = "Rainy NYC Drive POV #Shorts"
    elif re.search(r"(2[0-3]|0[0-4])\d{4}", src.name) or "night" in blob:
        if "Night" not in title and "Evening" not in title:
            title = "POV NYC Night Drive #Shorts"
    if not title.endswith("#Shorts"):
        title = f"{title.rstrip()} #Shorts"
    if len(title) > 100:
        title = title[:97].rstrip() + "…"
    desc = (
        f"{hook}\n\n"
        f"{tag} — real New York City drive footage.\n"
        f"Relaxing NYC POV drives every day.\n\n"
        f"#Shorts #NYC #NewYorkCity #NYCdrive #Manhattan #POV"
    )
    return {
        "out": str(out_path), "src": str(src), "lib": lib,
        "hook": hook, "tag": tag, "title": title, "description": desc,
        "tags": NYC_TAGS, "duration": dur,
        "cut_start": ss, "window": wmeta,
        "pick_score": wmeta.get("pick_score"),
    }


def upload(out: Path, title: str, desc: str, tags: str, privacy: str,
           dry_run: bool, publish_at: str = "") -> tuple[int, str]:
    py = str(VENV_PY) if VENV_PY.is_file() else sys.executable
    if publish_at:
        privacy = "private"
    cmd = [py, str(UPLOADER), "--video", str(out), "--title", title,
           "--description", desc, "--tags", tags, "--privacy", privacy]
    if publish_at:
        cmd += ["--publish-at", publish_at]
    if dry_run:
        cmd.append("--dry-run")
    print("=== upload:", out.name, "publishAt=" + (publish_at or "-"), flush=True)
    r = subprocess.run(cmd, text=True, capture_output=True)
    if r.stdout:
        print(r.stdout, end="" if r.stdout.endswith("\n") else "\n")
    if r.stderr:
        print(r.stderr, end="" if str(r.stderr).endswith("\n") else "\n", file=sys.stderr)
    vid = ""
    try:
        from edit_decision_ledger import parse_video_id_from_text

        vid = parse_video_id_from_text((r.stdout or "") + "\n" + (r.stderr or ""))
    except Exception:
        vid = ""
    return r.returncode, vid


def load_ledger() -> dict:
    if LEDGER.is_file():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"produced": []}


def save_ledger(led: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")


def publish_slots(n: int, date: datetime, start_hour_utc: int, gap_min: int) -> list[str]:
    base = date.replace(hour=start_hour_utc, minute=0, second=0,
                        microsecond=0, tzinfo=timezone.utc)
    return [(base + timedelta(minutes=gap_min * i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for i in range(n)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--libs",
        nargs="*",
        default=["dji_cache", "dji_backup"],
        choices=sorted(LIBS),
        help="Footage libraries to draw from (default: same DJI pool as NYC long).",
    )
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--duration", type=float, default=15.0)
    ap.add_argument("--hook", default="", help="Force a single hook caption.")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="unlisted")
    ap.add_argument("--schedule", action="store_true",
                    help="Stagger publishAt across a day (forces private).")
    ap.add_argument("--date", default="", help="Schedule date YYYY-MM-DD UTC; default tomorrow.")
    ap.add_argument("--start-hour-utc", type=int, default=13)
    ap.add_argument("--gap-min", type=int, default=70)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    seed = args.seed if args.seed is not None else int(datetime.now().strftime("%Y%m%d%H%M%S"))
    rng = random.Random(seed)

    slots: list[str] = []
    if args.schedule:
        if args.date:
            pub_date = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        else:
            pub_date = datetime.now(timezone.utc) + timedelta(days=1)
        slots = publish_slots(args.count, pub_date, args.start_hour_utc, args.gap_min)

    # Assign unique hooks per batch (shuffled, no repeats until pool exhausts).
    hook_order = list(HOOKS)
    rng.shuffle(hook_order)

    led = load_ledger()
    ok = 0
    for i in range(args.count):
        print(f"\n--- nyc hook short {i + 1}/{args.count} ---", flush=True)
        if args.hook:
            hk, tg = args.hook, ""
        else:
            hk, tg = hook_order[i % len(hook_order)]
        try:
            meta = produce(args.libs, args.duration, rng, i, hook=hk, tag=tg)
        except RuntimeError as exc:
            print(f"SKIP: {exc}", file=sys.stderr)
            continue
        print(f"SHORT_OK {meta['out']}")
        when = slots[i] if slots else ""
        video_id = ""
        if args.upload:
            rc, video_id = upload(Path(meta["out"]), meta["title"], meta["description"],
                                  meta["tags"], args.privacy, args.dry_run, when)
            meta["uploaded"] = (rc == 0 and not args.dry_run)
            meta["publish_at"] = when
            meta["video_id"] = video_id
        try:
            from edit_decision_ledger import record_pick_cut

            wmeta = meta.get("window") if isinstance(meta.get("window"), dict) else {}
            record_pick_cut(
                channel="nyc_shorts",
                sku="shorts_hook",
                source_path=meta["src"],
                cut_start=float(meta.get("cut_start") or 0),
                duration=float(meta.get("duration") or args.duration),
                pick_score=meta.get("pick_score"),
                feature_snapshot=wmeta.get("features") if isinstance(wmeta.get("features"), dict) else wmeta,
                title_template_id=str(meta.get("title") or "")[:80],
                video_id=video_id if meta.get("uploaded") else "",
                extra={
                    "out": meta.get("out"),
                    "lib": meta.get("lib"),
                    "window_reason": wmeta.get("reason"),
                    "publish_at": when,
                },
                repo=REPO,
            )
        except Exception as exc:
            print(f"WARN: edit_ledger skipped: {exc}", file=sys.stderr)
        led.setdefault("produced", []).append(
            {**{k: meta[k] for k in ("out", "src", "lib", "hook", "tag", "title")},
             "cut_start": meta.get("cut_start"),
             "video_id": video_id,
             "publish_at": when, "built_at": datetime.now(timezone.utc).isoformat()})
        save_ledger(led)
        ok += 1

    print(f"\n=== done: {ok}/{args.count} NYC hook shorts ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
