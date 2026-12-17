#!/usr/bin/env python3
"""Generate N unique deep-sleep prompts from the differentiation matrix and merge
a ``sleep`` entry into suno_prompts.json (for suno_batch_auto.py --only-category sleep).

Sleep hard rules baked into every prompt:
  felt-piano-first timbre · 45-55bpm · no melody/rhythm/percussion/buildup ·
  long/deep reverb · instrumental only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROMPTS_FILE = Path(__file__).parent / "suno_prompts.json"

# Matrix (timbre kept first — felt piano is the soul of deep sleep).
TIMBRE = [
    "Felt piano",
    "Muted piano",
    "Soft grand piano",
    "Music-box-like felt piano",
]
AMBIENCE = [
    "",                          # none
    "soft steady rain ambience",
    "slow ocean waves ambience",
    "distant night crickets",
    "crackling fireplace ambience",
    "soft distant wind",
]
PAD = [
    "",                          # none
    "warm low drone underneath",
    "soft string pad underneath",
    "gentle synth pad underneath",
]
BPM = [45, 48, 50, 52, 55]
SPACE = [
    "intimate close reverb",
    "distant hall reverb",
    "cathedral reverb",
]

NEG = "no melody, no rhythm, no percussion, no buildup, no climax, no vocals"


def build_prompt(timbre: str, ambience: str, pad: str, bpm: int, space: str) -> str:
    parts = [f"{timbre} for deep sleep", f"{bpm}bpm", "extremely slow and sparse"]
    if ambience:
        parts.append(ambience)
    if pad:
        parts.append(pad)
    parts.append(space)
    parts.append("long reverb tail")
    parts.append(NEG)
    parts.append("weightless and unchanging, instrumental only")
    return ", ".join(parts)


def generate(n: int) -> list[str]:
    """Deterministic spread across all 5 dimensions; guaranteed unique."""
    out: list[str] = []
    seen: set[str] = set()
    i = 0
    # Co-prime-ish strides so combinations spread instead of clustering.
    while len(out) < n and i < n * 50:
        timbre = TIMBRE[i % len(TIMBRE)]
        ambience = AMBIENCE[(i // 1) % len(AMBIENCE)]
        pad = PAD[(i // 2) % len(PAD)]
        bpm = BPM[(i // 3) % len(BPM)]
        space = SPACE[(i // 5) % len(SPACE)]
        p = build_prompt(timbre, ambience, pad, bpm, space)
        if p not in seen:
            seen.add(p)
            out.append(p)
        i += 1
    return out


def build_entry(variants: list[str], target: int, category: str = "sleep") -> dict:
    return {
        "category": category,
        "title": "Deep Sleep Piano",
        "style": "deep sleep felt piano, ambient, soft, instrumental, no vocals",
        "prompt": variants[0],
        "no_vocals": True,
        "skip_lyrics_check": True,
        "target": target,
        "n_songs": 2,
        "chunk_size": 6,
        "wait_sec": 320,
        "submit_gap": 8,
        "batch_delay": 45,
        "prompt_variants": variants,
    }


def merge_into_prompts(entry: dict, prompts_file: Path) -> None:
    cat = entry.get("category")
    data = json.loads(prompts_file.read_text(encoding="utf-8")) if prompts_file.exists() else []
    data = [e for e in data if e.get("category") != cat]
    data.append(entry)
    prompts_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--count", type=int, default=50)
    ap.add_argument("--category", default="sleep", help="Library category/folder name.")
    ap.add_argument("--target", type=int, default=None, help="Library target (default = count).")
    ap.add_argument("--prompts-file", type=Path, default=PROMPTS_FILE)
    ap.add_argument("--print-only", action="store_true")
    args = ap.parse_args()

    variants = generate(args.count)
    target = args.target if args.target is not None else len(variants)
    entry = build_entry(variants, target, category=args.category)

    if args.print_only:
        for i, v in enumerate(variants, 1):
            print(f"{i:>2}. {v}")
        print(f"\n[{len(variants)} unique prompts, target={target}]")
        return 0

    merge_into_prompts(entry, args.prompts_file)
    print(f"OK merged '{args.category}' entry into {args.prompts_file}")
    print(f"   unique prompts: {len(variants)}  target: {target}")
    print("   sample:")
    for v in variants[:3]:
        print(f"     - {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
