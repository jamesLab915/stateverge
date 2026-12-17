#!/usr/bin/env python3
"""Apply instrumental ambient companion profile to pending holiday variants.

Keeps variant names/slugs stable. Skips variants that already have 24 inbox
tracks (e.g. completed vocal christmas A/B). Regenerate suno prompts after run.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from copy import deepcopy
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config

CONFIG = REPO / "config/stateverge_holiday_albums_v1.json"
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
TARGET = 24

VOCAL_EXCLUDE = [
    "vocals",
    "singing",
    "lyrics",
    "choir vocals",
    "rap",
    "spoken word",
    "voice",
    "vocal chops",
    "lead vocal",
]

HOLIDAY_AMBIENT = {
    "christmas": "peaceful winter ambient companion",
    "easter": "spring renewal ambient companion",
    "halloween": "dark atmospheric ambient companion",
    "thanksgiving": "grateful autumn ambient companion",
    "new_year": "hopeful midnight ambient companion",
    "valentines": "warm intimate ambient companion",
    "summer": "sunlit calm ambient companion",
    "autumn": "melancholic fall ambient companion",
    "independence_day": "reflective patriotic ambient companion",
    "winter": "crystalline sleep ambient companion",
    "worship_seasonal": "contemplative soaking ambient companion",
}

TEXTURES = {
    "A": {
        "instrumentation": "soft synth pads, distant piano echoes, warm string swells, subtle room tone",
        "mood": "calm, comforting, gentle presence in the background",
        "tempo_bpm": 62,
        "intro": "soft pad fade-in over 8 bars, no percussion",
        "structure": "Texture opens → Motif emerges → Gentle swell → Return → Long decay fade",
        "style_ref": "Max Richter sleep textures, Ólafur Arnalds, Helios",
    },
    "B": {
        "instrumentation": "acoustic guitar harmonics, soft mallet, light shaker, warm analog pad undertone",
        "mood": "cozy, unhurried, like quiet company in the room",
        "tempo_bpm": 68,
        "intro": "single guitar harmonic, long reverb tail, 4 bars silence",
        "structure": "Sparse motif → Layer adds warmth → Mid swell (still soft) → Strip back → Fade",
        "style_ref": "Goldmund, Dustin O'Halloran, Library Tapes",
    },
    "C": {
        "instrumentation": "minimal piano or soft synth, long sustains, binaural-friendly space, no drums",
        "mood": "deep rest, stillness, background companion for sleep or focus",
        "tempo_bpm": 0,
        "intro": "silence, then barely-audible pad",
        "structure": "Silence → Subtle pad → Sparse notes → Peak stillness → Thin to single tone → Fade",
        "style_ref": "Nils Frahm, Marconi Union Weightless, Brian Eno ambient",
    },
}

# Preserve darker / seasonal character while staying instrumental.
HOLIDAY_OVERRIDES = {
    "halloween": {
        "A": {"mood": "eerie but restrained, cinematic suspense without jump scares"},
        "B": {"mood": "mysterious fog, playful-dark but never vocal"},
        "C": {"mood": "hypnotic midnight fog, unsettling stillness"},
    },
    "winter": {
        "C": {"mood": "complete stillness, deep sleep, unconscious rest"},
    },
}


def _track_count(slug: str) -> int:
    d = INBOX / slug
    if not d.is_dir():
        return 0
    return sum(1 for p in d.glob("*.mp3") if not p.name.startswith("._"))


def _merge_exclude(existing: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in [*existing, *VOCAL_EXCLUDE]:
        key = item.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item.strip())
    return out


def apply_variant(hk: str, vk: str, variant: dict) -> tuple[dict, bool]:
    cfg = load_config()
    slug = cfg.get_variant(hk, vk).slug
    if _track_count(slug) >= TARGET:
        return variant, False

    out = deepcopy(variant)
    tex = deepcopy(TEXTURES[vk])
    tex.update((HOLIDAY_OVERRIDES.get(hk) or {}).get(vk, {}))

    base = HOLIDAY_AMBIENT.get(hk, "seasonal ambient companion")
    out["genre"] = f"{base}, {tex.get('mood', 'calm').split(',')[0]}"
    out["instrumentation"] = tex["instrumentation"]
    out["mood"] = tex["mood"]
    out["tempo_bpm"] = tex["tempo_bpm"]
    out["intro"] = tex["intro"]
    out["structure"] = tex["structure"]
    out["style_ref"] = tex["style_ref"]
    out["voice"] = "INSTRUMENTAL ONLY"
    out["instrumental_only"] = True
    out["exclude"] = _merge_exclude(list(out.get("exclude") or []))

    label = cfg.raw["holidays"][hk]["label"]
    sub = "Ambient Companion · Background Music"
    if not str(out.get("thumbnail_subtitle") or "").lower().startswith("ambient"):
        out["thumbnail_subtitle"] = sub
    yt = str(out.get("youtube_title") or "")
    if "ambient" not in yt.lower() and "instrumental" not in yt.lower():
        name = str(out.get("name") or "Ambient")
        out["youtube_title"] = (
            f"{out.get('thumbnail_title') or name} | {label} {name} "
            f"| Peaceful Instrumental Ambient (No Vocals) 🎧"
        )
    tags = list(out.get("tags") or [])
    for t in ("ambient music", "instrumental music", "background music", "no vocals"):
        if t not in tags:
            tags.append(t)
    out["tags"] = tags[:12]
    return out, True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-slug", action="append", help="Apply even if 24 tracks exist")
    args = ap.parse_args()

    raw = json.loads(CONFIG.read_text(encoding="utf-8"))
    cfg = load_config()
    updated: list[str] = []
    skipped: list[str] = []

    for hk in cfg.holiday_keys():
        for vk in cfg.variant_keys(hk):
            slug = cfg.get_variant(hk, vk).slug
            force = slug in (args.force_slug or [])
            if not force and _track_count(slug) >= TARGET:
                skipped.append(f"{slug} ({TARGET}/24 done)")
                continue
            v = raw["holidays"][hk]["variants"][vk]
            new_v, changed = apply_variant(hk, vk, v)
            if changed:
                raw["holidays"][hk]["variants"][vk] = new_v
                updated.append(slug)

    if args.dry_run:
        print(f"would update {len(updated)} variants:")
        for s in updated:
            print(f"  {s}")
        print(f"skip {len(skipped)}:")
        for s in skipped[:10]:
            print(f"  {s}")
        return 0

    if updated:
        backup = CONFIG.with_suffix(".json.pre_ambient.bak")
        shutil.copy(CONFIG, backup)
        CONFIG.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"backup -> {backup}")
        print(f"updated {len(updated)} variants -> {CONFIG}")
        for s in updated:
            print(f"  {s}")
    else:
        print("no variants updated")
    if skipped:
        print(f"skipped {len(skipped)} (already complete)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
