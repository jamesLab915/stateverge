#!/usr/bin/env python3
"""Daily driver: build N music Shorts and schedule them across a day.

For each enabled music channel it scans the rendered MV folders, picks fresh
(song, variant) combinations that are not yet in the dedup ledger, builds a
vertical climax Short via ``make_short.produce_short`` (auto-falling back to
clean *ferry* footage when the MV has burned-in lyrics), then uploads it as
*private* with a staggered ``publishAt`` so YouTube publishes it later.

A single song can yield several Shorts (different energy windows + captions)
through the ``variant`` mechanism, which is how we reach 10/day without
re-using the exact same clip.

Examples::

    # Plan only, no encode/upload (see what would be scheduled):
    python3 scripts/music_shorts/schedule_shorts.py --plan-only

    # Build + dry-run upload (encode locally, no real publish):
    python3 scripts/music_shorts/schedule_shorts.py --dry-run

    # Real run: build 10 and schedule across tomorrow:
    python3 scripts/music_shorts/schedule_shorts.py --per-day 10
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import make_short as ms  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RENDERS = Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/renders")
LEDGER = REPO / "data" / "music_shorts" / "shorts_ledger.json"

# Channel -> render folders that hold its MVs (first match wins per song stem).
CHANNEL_RENDER_DIRS = {
    "music": [
        RENDERS / "stateverge_music_mvs",
        RENDERS / "stateverge_music_mvs_v2",
        RENDERS / "stateverge_music_sia_extra",
    ],
    "music_zh": [
        RENDERS / "stateverge_music_mvs_v3_zh",
    ],
    "pd_classic": [
        RENDERS / "stateverge_public_domain_classic_mvs",
    ],
}

# Preference order when several variants of the same song exist on disk.
_VARIANT_SUFFIXES = ("_final", "_composed", "_subtitled")
MAX_CLIMAX_VARIANTS = 4  # top-4 energy windows per song


def base_stem(stem: str) -> str:
    for suf in _VARIANT_SUFFIXES:
        if stem.endswith(suf):
            return stem[: -len(suf)]
    return stem


def discover_songs(channel: str) -> list[Path]:
    """Return one representative mp4 per song for a channel (prefer _final)."""
    by_base: dict[str, Path] = {}
    rank = {suf: i for i, suf in enumerate(_VARIANT_SUFFIXES)}
    for d in CHANNEL_RENDER_DIRS.get(channel, []):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.mp4")):
            if p.name.startswith("._") or "_short" in p.stem:
                continue
            b = base_stem(p.stem)
            cur = by_base.get(b)
            if cur is None:
                by_base[b] = p
                continue
            # Prefer the higher-ranked suffix (lower index).
            def _r(path: Path) -> int:
                for suf, i in rank.items():
                    if path.stem.endswith(suf):
                        return i
                return len(rank)
            if _r(p) < _r(cur):
                by_base[b] = p
    return [by_base[b] for b in sorted(by_base)]


def load_ledger() -> dict:
    if LEDGER.is_file():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"produced": {}, "daily": {}}


def save_ledger(led: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")


def key_of(channel: str, mv: Path, variant: int) -> str:
    return f"{channel}:{base_stem(mv.stem)}:v{variant}"


def _combos_for(channel: str, rng: random.Random) -> list[tuple[Path, int]]:
    """All (song, variant) combos for a channel, songs shuffled."""
    songs = discover_songs(channel)
    rng.shuffle(songs)
    lst: list[tuple[Path, int]] = []
    for v in range(MAX_CLIMAX_VARIANTS):
        for mv in songs:
            lst.append((mv, v))
    return lst


def plan_candidates(channels: list[str], per_day: int, produced: dict,
                    rng: random.Random) -> list[tuple[str, Path, int]]:
    """Round-robin across channels, escalating climax variant, skipping
    keys already in the ledger. Returns up to ``per_day`` (channel, mv, variant)."""
    combos = {ch: _combos_for(ch, rng) for ch in channels}
    picks: list[tuple[str, Path, int]] = []
    ptr = {ch: 0 for ch in channels}
    active = [ch for ch in channels if combos[ch]]
    while len(picks) < per_day and active:
        for ch in list(active):
            if len(picks) >= per_day:
                break
            advanced = False
            while ptr[ch] < len(combos[ch]):
                mv, v = combos[ch][ptr[ch]]
                ptr[ch] += 1
                k = key_of(ch, mv, v)
                # Only an actually-published key is "consumed"; dry-runs don't block.
                if produced.get(k, {}).get("uploaded"):
                    continue
                picks.append((ch, mv, v))
                advanced = True
                break
            if not advanced and ptr[ch] >= len(combos[ch]):
                active.remove(ch)
    return picks


def plan_per_channel(channels: list[str], per_channel: int, produced: dict,
                     rng: random.Random) -> list[tuple[str, Path, int]]:
    """Pick up to ``per_channel`` fresh combos PER channel, then interleave
    round-robin so the publish slots alternate channels nicely."""
    by_ch: dict[str, list[tuple[str, Path, int]]] = {}
    for ch in channels:
        chosen: list[tuple[str, Path, int]] = []
        for mv, v in _combos_for(ch, rng):
            if len(chosen) >= per_channel:
                break
            k = key_of(ch, mv, v)
            if produced.get(k, {}).get("uploaded"):
                continue
            chosen.append((ch, mv, v))
        by_ch[ch] = chosen
    # Interleave.
    picks: list[tuple[str, Path, int]] = []
    for i in range(per_channel):
        for ch in channels:
            if i < len(by_ch[ch]):
                picks.append(by_ch[ch][i])
    return picks


def publish_slots(n: int, date: datetime, start_hour_utc: int,
                  gap_min: int) -> list[str]:
    """N ISO8601 ``Z`` timestamps spaced ``gap_min`` apart from start hour."""
    base = date.replace(hour=start_hour_utc, minute=0, second=0,
                        microsecond=0, tzinfo=timezone.utc)
    out = []
    for i in range(n):
        t = base + timedelta(minutes=gap_min * i)
        out.append(t.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channels", nargs="*", default=sorted(CHANNEL_RENDER_DIRS),
                    help="Subset of channels to schedule.")
    ap.add_argument("--per-day", type=int, default=10,
                    help="Total shorts/day across channels (ignored if --per-channel set).")
    ap.add_argument("--per-channel", type=int, default=0,
                    help="If >0, build this many shorts per channel (total = N x channels).")
    ap.add_argument("--date", default="",
                    help="Publish date YYYY-MM-DD (UTC); default = tomorrow.")
    ap.add_argument("--start-hour-utc", type=int, default=13,
                    help="First publish slot hour in UTC (13Z ~ 09:00 ET).")
    ap.add_argument("--gap-min", type=int, default=70,
                    help="Minutes between consecutive publish slots.")
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=None,
                    help="Shuffle seed; default derived from the publish date.")
    ap.add_argument("--plan-only", action="store_true",
                    help="Print the schedule plan; do not encode or upload.")
    ap.add_argument("--dry-run", action="store_true",
                    help="Encode locally and dry-run the upload (no real publish).")
    ap.add_argument("--no-upload", action="store_true",
                    help="Encode only; skip upload entirely.")
    args = ap.parse_args()

    channels = [c for c in args.channels if c in CHANNEL_RENDER_DIRS]
    if not channels:
        print("ERROR: no valid channels", file=sys.stderr)
        return 2

    if args.date:
        pub_date = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    else:
        pub_date = datetime.now(timezone.utc) + timedelta(days=1)
    date_key = pub_date.strftime("%Y-%m-%d")
    seed = args.seed if args.seed is not None else int(pub_date.strftime("%Y%m%d"))
    rng = random.Random(seed)

    led = load_ledger()
    produced = led.setdefault("produced", {})
    daily = led.setdefault("daily", {})
    if daily.get(date_key):
        print(f"NOTE: {date_key} already has {len(daily[date_key])} scheduled keys "
              f"in the ledger; new picks will be added on top.", flush=True)

    if args.per_channel > 0:
        picks = plan_per_channel(channels, args.per_channel, produced, rng)
    else:
        picks = plan_candidates(channels, args.per_day, produced, rng)
    if not picks:
        print("No fresh (song, variant) combos left to schedule. "
              "Render more MVs or raise MAX_CLIMAX_VARIANTS.", flush=True)
        return 0
    slots = publish_slots(len(picks), pub_date, args.start_hour_utc, args.gap_min)

    print(f"=== schedule plan for {date_key} (UTC) — {len(picks)} shorts ===")
    for (ch, mv, v), when in zip(picks, slots):
        print(f"  {when}  [{ch:9}] v{v}  {base_stem(mv.stem)}")
    if args.plan_only:
        return 0

    ok = 0
    for (ch, mv, v), when in zip(picks, slots):
        k = key_of(ch, mv, v)
        print(f"\n--- building {k}  publishAt={when} ---", flush=True)
        try:
            meta = ms.produce_short(mv, ch, duration=args.duration, variant=v,
                                    source_mode="auto", verbose=True)
        except (FileNotFoundError, RuntimeError) as exc:
            print(f"SKIP {k}: build failed: {exc}", file=sys.stderr)
            continue

        rec = {
            "channel": ch, "mv": str(mv), "variant": v,
            "out": meta["out"], "title": meta["title"], "caption": meta["caption"],
            "used_ferry": meta.get("used_ferry"),
            "publish_at": when, "built_at": datetime.now(timezone.utc).isoformat(),
            "video_id": "", "uploaded": False,
        }

        if args.no_upload:
            rec["uploaded"] = False
        else:
            rc = ms.upload(ch, Path(meta["out"]), meta["title"], meta["description"],
                           meta["tags"], privacy="private", dry_run=args.dry_run,
                           publish_at=when)
            if rc == 0:
                rec["uploaded"] = not args.dry_run
            else:
                print(f"WARN upload rc={rc} for {k}", file=sys.stderr)

        produced[k] = rec
        if rec["uploaded"]:
            daily.setdefault(date_key, [])
            if k not in daily[date_key]:
                daily[date_key].append(k)
        save_ledger(led)
        ok += 1

    print(f"\n=== done: {ok}/{len(picks)} shorts processed for {date_key} ===")
    print(f"ledger: {LEDGER}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
