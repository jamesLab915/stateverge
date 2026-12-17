#!/usr/bin/env python3
"""Suno prompt batch generator with multiple style families.

Generates randomized, de-duplicated Suno song-description prompts for three
style families (gospel / mandarin / classical) by combining curated module
pools, and writes one CSV per family per run.

Stdlib only, offline, Python 3.11+.

Examples::

    python3 suno_prompt_gen.py                       # all families, 20 each
    python3 suno_prompt_gen.py --family gospel --count 30
    python3 suno_prompt_gen.py --family all --output /Volumes/SV_CACHE/suno_prompts/
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import random
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_OUTPUT = "/Volumes/SV_CACHE/suno_prompts/"

# ─────────────────────────────────────────────────────────────────────────────
# Module pools
# ─────────────────────────────────────────────────────────────────────────────

# --- gospel (Sia-inspired dark gospel pop) ----------------------------------
VOCAL = [
    "raw powerful male baritone, vulnerable and forward",
    "breathy tenor, emotionally restrained then explosive",
    "deep soulful bass, gravelly and intimate",
    "warm male vocal, doubled leads with ad-lib shouts",
    "husky male voice, whispering verse, belting chorus",
    "rich baritone, conversational verse, soaring hook",
]
RHYTHM = [
    "stomping backbeat, handclaps on 2 and 4",
    "slow burning pulse, sparse kick, building snare",
    "half-time feel, heavy low end, dramatic pauses",
    "gospel shuffle, syncopated claps, driving momentum",
    "sparse verse percussion, explosive chorus drums",
    "cinematic taiko-style hits, gospel groove",
]
ARRANGEMENT = [
    "brooding piano, low strings, reversed cymbal swells",
    "sparse acoustic guitar, swelling strings, brass finale",
    "organ drone, choir pads, cinematic percussion",
    "minimal piano intro, full orchestral climax, cathedral reverb",
    "cello ostinato, building brass, cymbal crashes",
    "rhodes piano, gospel organ stabs, string swells",
]
CHOIR = [
    "stacked male gospel harmonies, rising choir hums",
    "mixed choir swells, call and response, vocal layering",
    "solo voice to full choir explosion, cathedral bright",
    "tight background vocals, AHHH risers, dramatic amen cadence",
    "gospel choir staccato hits, sustained held notes",
    "whispered backing vocals verse, full choir eruption chorus",
]
EMOTION_ARC = [
    "surrender and redemption, broken to restored",
    "doubt to faith, darkness to light",
    "grief to hope, weeping to worship",
    "confession to freedom, ashes to glory",
    "loneliness to belonging, exile to homecoming",
    "shame to grace, hiding to standing",
]
GENRE_TAG = [
    "dark gospel pop, cinematic soul, emotional climax",
    "gospel R&B, orchestral pop, raw and soulful",
    "cinematic gospel, dramatic pop, cathedral sound",
    "soul gospel, epic pop, vulnerable and powerful",
    "contemporary gospel, cinematic ballad, powerful vocal",
    "gospel crossover, orchestral soul, stadium anthem",
]

# --- mandarin (Mandarin emotional ballad) -----------------------------------
VOCAL_ZH = [
    "温柔女声，气声开场，副歌爆发",
    "沙哑男声，低沉叙事，情感内敛",
    "清澈女高音，空灵飘渺，余音绕梁",
    "磁性男中音，娓娓道来，深情款款",
    "少女音色，甜而不腻，青春感伤",
    "成熟女声，沧桑感，故事感强",
]
RHYTHM_ZH = [
    "慢板，钢琴主导，轻柔弦乐",
    "中速情歌节奏，吉他拨弦，淡淡鼓刷",
    "抒情摇滚，电吉他扫弦，情绪递进",
    "民谣节拍，木吉他，口琴点缀",
    "都市流行，轻电音底，细腻打击乐",
    "古风节拍，古筝拨弦，现代编曲融合",
]
ARRANGEMENT_ZH = [
    "钢琴引入，弦乐铺底，副歌管弦全开",
    "吉他独奏开场，大提琴渐入，高潮层层叠加",
    "古筝+现代弦乐，东方韵味与流行融合",
    "极简钢琴，人声为主，结尾弦乐爆发",
    "合成器氛围垫，电钢琴，流行编曲",
    "笛子+弦乐，民族风骨，现代流行外衣",
]
EMOTION_ARC_ZH = [
    "思念与等待，离别到重逢",
    "青春遗憾，回忆与释怀",
    "爱而不得，心碎到成全",
    "异乡漂泊，归乡与归宿",
    "成长之痛，迷茫到坚定",
    "岁月流逝，珍惜与感恩",
]
GENRE_TAG_ZH = [
    "华语情歌，抒情流行，细腻感人",
    "国语ballad，古风融合，空灵唯美",
    "华语流行，都市情感，真实动人",
    "中文抒情，民谣风格，朴素深情",
    "华语R&B，现代编曲，情感充沛",
    "国风流行，东方韵味，现代诠释",
]

# --- classical (Public domain classical inspired) ---------------------------
INSTRUMENT = [
    "solo piano, romantic era style",
    "string quartet, classical chamber music",
    "full orchestra, symphonic grandeur",
    "piano and violin duo, lyrical and expressive",
    "solo cello, Bach-inspired, introspective",
    "woodwind ensemble, pastoral and gentle",
]
PERIOD_STYLE = [
    "Baroque counterpoint, J.S. Bach inspired",
    "Classical period, Mozart elegance and clarity",
    "Romantic era, Chopin nocturne style",
    "Impressionist, Debussy atmospheric textures",
    "Late Romantic, Brahms rich harmonies",
    "Early 20th century, Satie minimal simplicity",
]
MOOD_CLASSICAL = [
    "melancholic and introspective, slow and breathing",
    "joyful and bright, dancing rhythm",
    "dramatic and stormy, dynamic contrast",
    "peaceful and pastoral, flowing and gentle",
    "mysterious and searching, unresolved tension",
    "triumphant and majestic, bold and resolute",
]
STRUCTURE = [
    "ABA form, contrasting middle section",
    "theme and variations, evolving motif",
    "sonata exposition, development, recapitulation",
    "through-composed, continuous emotional journey",
    "rondo form, recurring main theme",
    "prelude style, free flowing, improvisatory",
]
GENRE_TAG_PD = [
    "classical instrumental, public domain style, timeless",
    "neoclassical, orchestral, cinematic and elegant",
    "classical piano, romantic, emotional depth",
    "chamber music, intimate, refined and expressive",
    "symphonic classical, grand, historically inspired",
    "solo instrumental, meditative, concert hall quality",
]

# ─────────────────────────────────────────────────────────────────────────────
# Family assembly definitions
# ─────────────────────────────────────────────────────────────────────────────


def _assemble_gospel(pick) -> tuple[str, dict]:
    mods = {
        "genre_tag": pick(GENRE_TAG),
        "vocal": pick(VOCAL),
        "rhythm": pick(RHYTHM),
        "arrangement": pick(ARRANGEMENT),
        "choir": pick(CHOIR),
        "emotion_arc": pick(EMOTION_ARC),
    }
    prompt = (
        f"{mods['genre_tag']}, {mods['vocal']}, {mods['rhythm']}, "
        f"{mods['arrangement']}, {mods['choir']}, "
        f"emotional arc: {mods['emotion_arc']}, "
        f"wide cinematic mix, dramatic, orchestral, vocal, gospel"
    )
    return prompt, mods


def _assemble_mandarin(pick) -> tuple[str, dict]:
    mods = {
        "genre_tag": pick(GENRE_TAG_ZH),
        "vocal": pick(VOCAL_ZH),
        "rhythm": pick(RHYTHM_ZH),
        "arrangement": pick(ARRANGEMENT_ZH),
        "emotion_arc": pick(EMOTION_ARC_ZH),
    }
    prompt = (
        f"{mods['genre_tag']}，{mods['vocal']}，{mods['rhythm']}，"
        f"{mods['arrangement']}，情感走向：{mods['emotion_arc']}，"
        f"制作精良，情感真实，适合华语流行市场"
    )
    return prompt, mods


def _assemble_classical(pick) -> tuple[str, dict]:
    mods = {
        "genre_tag": pick(GENRE_TAG_PD),
        "instrument": pick(INSTRUMENT),
        "period_style": pick(PERIOD_STYLE),
        "mood": pick(MOOD_CLASSICAL),
        "structure": pick(STRUCTURE),
    }
    prompt = (
        f"{mods['genre_tag']}, {mods['instrument']}, {mods['period_style']}, "
        f"{mods['mood']}, structure: {mods['structure']}, "
        f"high fidelity recording, concert quality, timeless"
    )
    return prompt, mods


FAMILIES: dict[str, dict] = {
    "gospel": {
        "assemble": _assemble_gospel,
        "pools": [GENRE_TAG, VOCAL, RHYTHM, ARRANGEMENT, CHOIR, EMOTION_ARC],
    },
    "mandarin": {
        "assemble": _assemble_mandarin,
        "pools": [GENRE_TAG_ZH, VOCAL_ZH, RHYTHM_ZH, ARRANGEMENT_ZH, EMOTION_ARC_ZH],
    },
    "classical": {
        "assemble": _assemble_classical,
        "pools": [GENRE_TAG_PD, INSTRUMENT, PERIOD_STYLE, MOOD_CLASSICAL, STRUCTURE],
    },
}


def possible_combinations(family: str) -> int:
    return math.prod(len(p) for p in FAMILIES[family]["pools"])


# ─────────────────────────────────────────────────────────────────────────────
# Cross-run dedup: load previously generated prompts from existing CSVs
# ─────────────────────────────────────────────────────────────────────────────


def load_existing_prompts(output_dir: Path, family: str) -> set[str]:
    seen: set[str] = set()
    for csv_path in glob.glob(str(output_dir / "*.csv")):
        try:
            with open(csv_path, "r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    if (row.get("family") or "").strip() == family:
                        p = (row.get("prompt") or "").strip()
                        if p:
                            seen.add(p)
        except (OSError, csv.Error):
            continue
    return seen


# ─────────────────────────────────────────────────────────────────────────────
# Generation
# ─────────────────────────────────────────────────────────────────────────────


def generate_family(
    family: str, count: int, existing: set[str], rng: random.Random
) -> list[tuple[str, dict]]:
    assemble = FAMILIES[family]["assemble"]
    total_possible = possible_combinations(family)
    available = max(0, total_possible - len(existing))
    target = min(count, available)

    results: list[tuple[str, dict]] = []
    run_seen: set[str] = set()
    pick = rng.choice
    # Generous attempt budget; combinatorial space is large vs. requested counts.
    max_attempts = max(2000, target * 400)
    attempts = 0
    while len(results) < target and attempts < max_attempts:
        attempts += 1
        prompt, mods = assemble(pick)
        if prompt in existing or prompt in run_seen:
            continue
        run_seen.add(prompt)
        results.append((prompt, mods))

    if len(results) < count:
        shortfall = count - len(results)
        print(
            f"  ⚠️  {family}: requested {count}, produced {len(results)} "
            f"(unique space nearly exhausted; {shortfall} short).",
            file=sys.stderr,
        )
    return results


def write_csv(
    output_dir: Path, family: str, stamp: str, rows: list[tuple[str, dict]]
) -> Path:
    out_path = output_dir / f"{family}_{stamp}.csv"
    with open(out_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["#", "prompt", "family", "modules_used"])
        for i, (prompt, mods) in enumerate(rows, 1):
            writer.writerow(
                [i, prompt, family, json.dumps(mods, ensure_ascii=False)]
            )
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Suno multi-family prompt batch generator (stdlib only)."
    )
    ap.add_argument(
        "--family",
        choices=("gospel", "mandarin", "classical", "all"),
        default="all",
        help="Style family to generate (default: all).",
    )
    ap.add_argument(
        "--count",
        type=int,
        default=20,
        help="Number of prompts per family (default: 20).",
    )
    ap.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help=f"Output directory (default: {DEFAULT_OUTPUT}).",
    )
    ap.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional RNG seed for reproducible runs.",
    )
    args = ap.parse_args(argv)

    if args.count < 1:
        print("ERROR: --count must be >= 1", file=sys.stderr)
        return 2

    output_dir = Path(args.output).expanduser()
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"ERROR: cannot create output dir {output_dir}: {exc}", file=sys.stderr)
        return 2

    families = (
        ["gospel", "mandarin", "classical"] if args.family == "all" else [args.family]
    )
    rng = random.Random(args.seed)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")

    summary: list[tuple[str, int, int, Path]] = []
    for family in families:
        existing = load_existing_prompts(output_dir, family)
        rows = generate_family(family, args.count, existing, rng)
        out_path = write_csv(output_dir, family, stamp, rows)
        summary.append((family, len(rows), possible_combinations(family), out_path))

    label_w = max(len(f) for f, *_ in summary) + 1
    print()
    for family, n, combos, _ in summary:
        print(
            f"  {family + ':':<{label_w + 1}} {n} prompts generated "
            f"({combos} possible combinations)"
        )
    print(f"  saved to {output_dir}{os.sep if not str(output_dir).endswith(os.sep) else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
