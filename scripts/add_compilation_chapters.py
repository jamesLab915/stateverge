#!/usr/bin/env python3
"""Add YouTube chapters (tracklist timestamps) to the emotion compilations.

Deterministically reconstructs each compilation's audio timeline (same track
selection + 2s crossfade math used by build_emotion_compilation.py), resolves a
real track title per channel, then writes a `0:00`-anchored chapter block into
the live video description.

Usage:
    add_compilation_chapters.py [--apply] [--only en_sleep,zh_missing]
Default is a dry run.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
for p in (str(REPO), str(REPO / "scripts"), str(REPO / "scripts" / "nyc_auto")):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_emotion_compilation as B  # noqa: E402
from update_published_titles import CHANNELS as TOK_CHANNELS, _service  # noqa: E402
from agents.music_video_renderer import probe_duration  # noqa: E402

COMP_DIR = Path("/Volumes/SV_CACHE/renders/emotion_compilations")
RESULTS = COMP_DIR / "upload_results.json"
CROSSFADE = 2.0
MIN_GAP = 11.0          # YouTube requires >=10s between chapters
MAX_CHAPTERS = 50
CHAPTERS_HEADER = "🎵 Tracklist"


def _ts(t: float) -> str:
    t = int(round(t))
    h, m, s = t // 3600, (t % 3600) // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _en_title_map() -> dict[str, str]:
    a = B._load(REPO / "data/music_library/en_v2/albums_en.json")
    out: dict[str, str] = {}
    for al in a.get("albums") or []:
        for t in al.get("tracks") or []:
            name = Path(str(t.get("audio_path") or t.get("audio_file") or "")).name
            if name and t.get("title"):
                out[name] = str(t["title"]).strip()
    return out


def _pd_title_map() -> dict[str, str]:
    m = B._load(REPO / "config/stateverge_public_domain_classic_title_map.json")
    return {k: str(v.get("song_title") or "").strip() for k, v in m.items()}


def _zh_title_map() -> dict[str, str]:
    led = B._load(TOK_CHANNELS["zh"]["ledger"])
    out: dict[str, str] = {}
    for r in (led.get("entries") or {}).values():
        tf = str(r.get("track_file") or "")
        st = str(r.get("song_title") or "").strip()
        if tf and st:
            out[tf] = st
    return out


def _resolve_title(ch: str, p: Path, tmap: dict, tax: dict, bucket: str, n: int) -> str:
    if ch == "en":
        return tmap.get(p.name, p.stem)
    if ch == "pd":
        return tmap.get(f"{p.parent.name}/{p.stem}") or p.stem.replace("_", " ").title()
    # zh: ledger title or a tasteful bucket-themed fallback
    if p.name in tmap:
        return tmap[p.name]
    label = (tax.get("emotions", {}).get(bucket, {}) or {}).get("zh") or bucket
    return f"{label} · {n:02d}"


def _build_chapters(ch: str, bucket: str, audio_dur: float, tmap: dict, tax: dict) -> list[tuple[float, str]]:
    spec = B.CHANNELS[ch]
    if spec["kind"] == "song_members":
        base = B._en_audio_for_bucket(spec, tax, bucket)
    else:
        base = B._folder_audio_for_bucket(spec, tax, bucket)
    if not base:
        return []
    chapters: list[tuple[float, str]] = []
    off = 0.0
    i = 0
    cache: dict[str, float] = {}
    while off < audio_dur - 5 and len(chapters) < MAX_CHAPTERS * 2:
        p = base[i % len(base)]
        title = _resolve_title(ch, p, tmap, tax, bucket, i + 1)
        chapters.append((off, title))
        d = cache.get(str(p))
        if d is None:
            d = probe_duration(p)
            cache[str(p)] = d
        off += max(1.0, d - CROSSFADE)
        i += 1
    # enforce >=10s gaps + de-dup consecutive identical titles
    cleaned: list[tuple[float, str]] = []
    for t, title in chapters:
        if cleaned and t - cleaned[-1][0] < MIN_GAP:
            continue
        if cleaned and title == cleaned[-1][1]:
            title = f"{title} (cont.)"
        cleaned.append((t, title))
        if len(cleaned) >= MAX_CHAPTERS:
            break
    if cleaned:
        cleaned[0] = (0.0, cleaned[0][1])  # anchor first at 0:00
    return cleaned


def _merge_description(desc: str, block: str) -> str:
    if CHAPTERS_HEADER in desc:
        head = desc.split(CHAPTERS_HEADER, 1)[0].rstrip()
        return f"{head}\n\n{block}"
    return f"{desc.rstrip()}\n\n{block}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = {r["key"]: r for r in json.loads(RESULTS.read_text())}
    tax_cache: dict[str, dict] = {}
    tmaps = {"en": _en_title_map(), "pd": _pd_title_map(), "zh": _zh_title_map()}
    svc: dict[str, object] = {}

    for mp in sorted(COMP_DIR.glob("*_upload_meta.json")):
        meta = json.loads(mp.read_text())
        ch, bucket = meta["channel"], meta["emotion"]
        key = f"{ch}_{bucket}"
        if only and key not in only:
            continue
        res = results.get(key)
        if not res or res.get("status") != "uploaded":
            continue
        tax = tax_cache.get(ch) or B._load(B.CHANNELS[ch]["taxonomy"])
        tax_cache[ch] = tax
        chapters = _build_chapters(ch, bucket, float(meta.get("duration_sec") or 3593), tmaps[ch], tax)
        if len(chapters) < 3:
            print(f"\n##### {key}: only {len(chapters)} chapters — skipped")
            continue
        block = CHAPTERS_HEADER + "\n" + "\n".join(f"{_ts(t)} {title}" for t, title in chapters)
        print(f"\n##### {key}  [{res['video_id']}]  {len(chapters)} chapters")
        print("  " + block.replace("\n", "\n  "))

        if args.apply:
            yt = svc.get(ch) or _service(TOK_CHANNELS[ch]["token"])
            svc[ch] = yt
            cur = yt.videos().list(part="snippet", id=res["video_id"]).execute()["items"][0]["snippet"]
            cur["description"] = _merge_description(cur.get("description") or "", block)
            yt.videos().update(part="snippet", body={"id": res["video_id"], "snippet": cur}).execute()
            print(f"  UPDATED {res['video_id']}")

    print(f"\n{'APPLIED' if args.apply else 'DRY RUN'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
