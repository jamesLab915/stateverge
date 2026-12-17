#!/usr/bin/env python3
"""
Diversify Suno prompt_variants for all holiday albums:
  1. Vary style per song: key, BPM, instrumentation focus, artist reference
  2. Generate unique lyrics for vocal (no_vocals=False) variants via Claude API

Usage:
  python diversify_suno_prompts.py                          # all holidays
  python diversify_suno_prompts.py --holiday christmas      # one holiday
  python diversify_suno_prompts.py --dry-run                # preview, no write
  python diversify_suno_prompts.py --lyrics-only            # only add lyrics (no style changes)
  python diversify_suno_prompts.py --style-only             # only diversify style
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

# ── OpenAI API ────────────────────────────────────────────────────────────────
try:
    import openai as _openai_mod
    _HAS_OPENAI = True
except ImportError:
    _HAS_OPENAI = False

REPO = Path(__file__).resolve().parents[2]
ALBUMS_DIR = REPO / "data" / "holiday_albums"

# ── Musical key rotation (24 positions, major + relative minor pairs) ─────────
# Each index maps to a key; cycling through 24 songs gives good coverage.
KEYS_24 = [
    "C major", "G major", "D major", "A major",
    "E major", "B major", "F# major", "Db major",
    "Ab major", "Eb major", "Bb major", "F major",
    "A minor", "E minor", "B minor", "F# minor",
    "C# minor", "G# minor", "D# minor", "Bb minor",
    "F minor", "C minor", "G minor", "D minor",
]

# BPM variation table: index → delta applied to base BPM
BPM_DELTAS = [-12, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10, 12,
               -10, -6, -4, -2, 0, 2, 4, 6, 8, 10, -8, -4]

# Arrangement focus lines — rotated per song
ARRANGEMENT_FOCUS = [
    "piano leads the melody throughout",
    "strings carry the main theme, piano accompanies",
    "full ensemble intro, piano solo mid-section",
    "sparse opening, builds to full arrangement by chorus",
    "chamber texture — piano, cello, light percussion only",
    "layered orchestral swell on chorus, intimate verse",
    "solo piano verse, choir joins on chorus",
    "guitar and piano trade melody, strings underneath",
    "breathy intro, crescendo builds over 4 bars",
    "minimalist first half, full arrangement second half",
    "counterpoint between two lead voices",
    "single sustained pad opens, melody enters bar 4",
    "rhythmic piano ostinato drives the whole piece",
    "brass fanfare intro, mellows into string-led verse",
    "pizzicato strings open, arco joins at chorus",
    "acoustic guitar leads, orchestra supports",
    "piano solo — no other instruments until bridge",
    "woodwind melody over string bed",
    "harp glissandos punctuate transitions",
    "celesta carries the main theme",
    "piano + bass + soft drums — jazz trio texture",
    "organ sustains under melodic piano runs",
    "string quartet only — no piano",
    "full ensemble from bar 1, no build-up needed",
]

# Style descriptor pools per genre — NO artist names (Suno blocks them)
STYLE_POOLS: dict[str, list[str]] = {
    "orchestral": [
        "sweeping Hollywood orchestral score", "intimate chamber orchestra",
        "epic cinematic brass and strings", "delicate neoclassical string quartet",
        "grand symphonic buildup", "sparse woodwind-led orchestral texture",
        "romantic orchestral ballad", "minimalist modern classical ensemble",
    ],
    "gospel": [
        "jubilant contemporary gospel choir", "soul-stirring Black church tradition",
        "intimate praise and worship piano", "rousing gospel with Hammond organ",
        "spirit-filled urban gospel ensemble", "tender congregational hymn feel",
        "powerful gospel choir with melismatic runs", "warm devotional gospel pop",
    ],
    "ambient": [
        "glacial neoclassical ambient soundscape", "warm tape-saturated drone ambient",
        "binaural deep focus ambient bed", "minimalist piano with long reverb tail",
        "ethereal generative ambient texture", "slow-evolving tonal drone",
        "meditation ambient with sparse piano", "soft spatial ambient with field recordings",
    ],
    "folk": [
        "intimate fingerpicked acoustic folk", "pastoral indie folk with layered harmonies",
        "warm lo-fi singer-songwriter ballad", "chamber folk with cello and guitar",
        "melancholic acoustic Americana", "gentle country-folk storytelling",
        "sparse acoustic folk with breathy vocals", "organic indie folk ensemble",
    ],
    "jazz": [
        "late-night piano trio jazz", "cool modal jazz with brushed drums",
        "intimate solo piano jazz ballad", "warm bossa nova jazz feel",
        "slow jazz waltz with soft upright bass", "introspective post-bop piano",
        "mellow vocal jazz lounge feel", "gentle swing with feathered cymbals",
    ],
    "pop": [
        "polished adult contemporary pop ballad", "intimate piano-led pop song",
        "warm R&B-tinged pop with lush production", "cinematic pop with swelling strings",
        "soft soul-pop with breathy lead vocal", "understated indie pop production",
        "emotional mid-tempo pop anthem", "minimalist vocal pop with sparse arrangement",
    ],
    "rock": [
        "heartland rock with acoustic and electric guitar", "mellow alternative rock ballad",
        "warm classic rock feel with organ", "understated indie rock with jangly guitar",
        "slow-burn rock with building dynamics", "folk-rock with harmonica and slide guitar",
        "soft rock with lush vocal harmonies", "stripped-back rock ballad",
    ],
    "electronic": [
        "downtempo electronic with organic textures", "chillwave synth with warm tape hiss",
        "ambient electronic with slow arpeggios", "lo-fi electronic with vinyl crackle",
        "modern electronic with neoclassical piano", "deep atmospheric electronic soundscape",
        "slow IDM with textured pads", "subtle glitch ambient with piano melody",
    ],
    "worship": [
        "contemporary worship with soaring vocals", "intimate devotional piano worship",
        "anthemic modern worship with electric guitar", "reverent acoustic worship set",
        "powerful congregational worship build", "gentle soaking worship atmosphere",
        "Spirit-led spontaneous worship feel", "modern hymn reimagined with full band",
    ],
    "default": [
        "glacial neoclassical ambient", "warm minimalist piano texture",
        "ethereal ambient soundscape", "intimate chamber music feel",
        "organic acoustic atmosphere", "slow meditative instrumental",
        "lush cinematic texture", "sparse contemplative arrangement",
    ],
}


def _detect_genre(category: str, style: str) -> str:
    text = (category + " " + style).lower()
    if any(w in text for w in ("orchestral", "cinematic", "symphon")):
        return "orchestral"
    if any(w in text for w in ("gospel", "choir", "worship", "spirit")):
        return "gospel" if "gospel" in text else "worship"
    if any(w in text for w in ("ambient", "sleep", "drone", "pad", "eno")):
        return "ambient"
    if any(w in text for w in ("folk", "acoustic", "singer-songwriter", "americana")):
        return "folk"
    if any(w in text for w in ("jazz", "swing", "bebop", "blues")):
        return "jazz"
    if any(w in text for w in ("electronic", "synth", "lo-fi", "chillwave")):
        return "electronic"
    if any(w in text for w in ("rock", "guitar", "band")):
        return "rock"
    if any(w in text for w in ("pop", "ballad", "r&b", "rb", "soul")):
        return "pop"
    return "default"


def _extract_base_bpm(style: str) -> int:
    m = re.search(r"\b(\d{2,3})\s*BPM", style, re.IGNORECASE)
    return int(m.group(1)) if m else 90


def _replace_bpm(style: str, new_bpm: int) -> str:
    return re.sub(r"\b\d{2,3}\s*BPM", f"{new_bpm} BPM", style, flags=re.IGNORECASE)


def _replace_key(style: str, new_key: str) -> str:
    """Replace the first key mention in style string."""
    pattern = re.compile(
        r"\b([A-G][b#]?\s*(major|minor|maj|min)(\s*→[^,]+)?)",
        re.IGNORECASE,
    )
    m = pattern.search(style)
    if m:
        return style[: m.start()] + new_key + style[m.end() :]
    return style


def _replace_artist(style: str, pool: list[str], index: int) -> str:
    """Replace 'in the style of X' artist reference."""
    artist = pool[index % len(pool)]
    new_ref = f"in the style of {artist}"
    replaced = re.sub(
        r"in the style of [^,\n]+", new_ref, style, flags=re.IGNORECASE, count=1
    )
    if replaced == style:
        # no existing reference → append
        style = style.rstrip(", ") + f", {new_ref}"
        return style
    return replaced


_KNOWN_ARTISTS = [
    "Ólafur Arnalds", "Olafur Arnalds", "Nils Frahm", "Max Richter",
    "Brian Eno", "Marconi Union", "Stars of the Lid", "Johann Johannsson",
    "William Basinski", "Jon Hopkins", "Kiasmos", "Tycho", "Bonobo", "Moby",
    "Helios", "Boards of Canada", "Aphex Twin", "Four Tet",
    "Sufjan Stevens", "Bon Iver", "Fleet Foxes", "Iron & Wine", "Nick Drake",
    "Jose Gonzalez", "Simon & Garfunkel", "Carole King",
    "Bill Evans", "Miles Davis", "Keith Jarrett", "Ahmad Jamal", "Chet Baker",
    "Diana Krall", "Thelonious Monk", "John Coltrane",
    "John Williams", "Howard Shore", "Hans Zimmer", "James Horner",
    "Michael Giacchino", "Ennio Morricone", "Aaron Copland", "Bernard Herrmann",
    "CeCe Winans", "Kirk Franklin", "Fred Hammond", "Tasha Cobbs",
    "Donnie McClurkin", "Andraé Crouch",
    "Hillsong Worship", "Bethel Music", "Chris Tomlin", "Phil Wickham",
    "Kari Jobe", "Matt Redman", "Elevation Worship", "Maverick City Music",
    "Maverick City", "Weightless",
    "Adele", "Sam Smith", "John Legend", "Alicia Keys", "SZA", "H.E.R.",
    "Bruno Mars", "Charlie Puth",
    "Bruce Springsteen", "Tom Petty", "Fleetwood Mac", "R.E.M.", "Counting Crows",
]


def _remove_artist_refs(style: str) -> str:
    """Strip 'in the style of X' phrases and bare artist names — Suno blocks them."""
    s = re.sub(r",?\s*in the style of [^,\n\"]+", "", style, flags=re.IGNORECASE)
    for name in _KNOWN_ARTISTS:
        s = re.sub(r",?\s*" + re.escape(name) + r"\b", "", s, flags=re.IGNORECASE)
    # Collapse double commas / trailing commas
    s = re.sub(r",\s*,", ",", s)
    return s.strip(", ")


def diversify_style(base_style: str, index: int, category: str) -> str:
    """Return a per-song varied style string — no artist names."""
    genre = _detect_genre(category, base_style)
    pool  = STYLE_POOLS.get(genre, STYLE_POOLS["default"])

    base_bpm = _extract_base_bpm(base_style)
    new_bpm  = max(50, min(160, base_bpm + BPM_DELTAS[index % len(BPM_DELTAS)]))
    new_key  = KEYS_24[index % 24]
    arr_note = ARRANGEMENT_FOCUS[index % len(ARRANGEMENT_FOCUS)]
    style_desc = pool[index % len(pool)]

    s = _remove_artist_refs(base_style)
    s = _replace_bpm(s, new_bpm)
    s = _replace_key(s, new_key)

    # Replace or append style descriptor
    if len(s) < 600:
        s = s.rstrip(", ") + f", {style_desc}, {arr_note}"

    return s


# ── Lyrics generation ─────────────────────────────────────────────────────────
LYRICS_SYSTEM = """You are a professional songwriter. Write complete song lyrics that are:
- Emotionally resonant and specific to the given theme and title
- Structured with clear section tags: [Intro] [Verse 1] [Pre-chorus] [Chorus] [Verse 2] [Bridge] [Final Chorus]
- Singable, natural, not preachy — specific imagery over generic statements
- Between 200-350 words total
- Each chorus and final chorus must be identical (for repeatability)
- The bridge should be a departure — emotional peak or contrast
Output ONLY the lyrics with section tags. No preamble, no explanation."""


def generate_lyrics(client, title: str, holiday: str, style_hint: str, prompt_hint: str) -> str:
    """Call OpenAI to generate unique lyrics for one song."""
    user_msg = f"""Title: {title}
Holiday: {holiday}
Musical style: {style_hint[:200]}
Theme/mood: {prompt_hint[:300]}

Write complete original song lyrics."""

    resp = client.chat.completions.create(
        model=client._model,
        max_tokens=800,
        messages=[
            {"role": "system", "content": LYRICS_SYSTEM},
            {"role": "user", "content": user_msg},
        ],
    )
    return resp.choices[0].message.content.strip()


# ── Main processing ───────────────────────────────────────────────────────────
def process_file(
    fp: Path,
    *,
    dry_run: bool = False,
    lyrics_only: bool = False,
    style_only: bool = False,
    client=None,
) -> int:
    """Process one prompts JSON file. Returns count of variants modified."""
    data = json.loads(fp.read_text(encoding="utf-8"))
    holiday = fp.parent.name
    changed = 0

    for entry in data:
        if "category" not in entry:
            continue

        variants = entry.get("prompt_variants", [])
        if not variants:
            continue

        cat       = entry["category"]
        no_vocals = bool(entry.get("no_vocals", True))
        base_style = entry.get("style", "")

        print(f"\n  [{cat}] {len(variants)} variants  no_vocals={no_vocals}")

        for i, v in enumerate(variants):
            if not isinstance(v, dict):
                continue

            # ── Style diversification ─────────────────────────────────────
            if not lyrics_only:
                v_style = v.get("style") or base_style
                if v_style:
                    new_style = diversify_style(v_style, i, cat)
                    if new_style != v_style:
                        v["style"] = new_style
                        changed += 1

            # ── Lyrics generation (vocal tracks only) ────────────────────
            if not style_only and not no_vocals and client:
                if v.get("lyrics"):
                    print(f"    [{i:02d}] lyrics already present, skip")
                    continue
                title = v.get("title") or entry.get("title") or f"Song {i+1}"
                style_hint = v.get("style") or base_style
                prompt_hint = v.get("prompt") or entry.get("prompt") or ""
                print(f"    [{i:02d}] generating lyrics: {title[:50]} …", end=" ", flush=True)
                try:
                    lyrics = generate_lyrics(client, title, holiday, style_hint, prompt_hint)
                    v["lyrics"] = lyrics
                    changed += 1
                    print("✅")
                    time.sleep(0.3)  # gentle rate limit
                except Exception as e:
                    print(f"❌ {e}")

    if changed and not dry_run:
        fp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  → saved {fp.relative_to(REPO)}")
    elif dry_run:
        print(f"  → DRY RUN, would write {fp.relative_to(REPO)}")

    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Diversify Suno prompts (style + lyrics)")
    parser.add_argument("--holiday", default=None, help="Process only this holiday folder name")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--lyrics-only", action="store_true", help="Only generate lyrics, skip style changes")
    parser.add_argument("--style-only", action="store_true", help="Only diversify style, skip lyrics")
    parser.add_argument("--api-key", default=None, help="OpenAI API key (or set OPENAI_API_KEY in .env)")
    args = parser.parse_args()

    need_lyrics = not args.style_only
    client = None

    if need_lyrics:
        if not _HAS_OPENAI:
            print("⚠️  openai package not installed — pip install openai")
        else:
            import os
            from dotenv import load_dotenv
            load_dotenv(REPO / ".env")
            key   = args.api_key or os.environ.get("OPENAI_API_KEY", "")
            model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
            if key:
                client = _openai_mod.OpenAI(api_key=key)
                client._model = model          # stash for generate_lyrics()
                print(f"✅  OpenAI API ready — model={model}")
            else:
                print("⚠️  No OPENAI_API_KEY in .env — skipping lyrics generation")

    files = sorted(ALBUMS_DIR.rglob("*_suno_prompts.json"))
    if args.holiday:
        files = [f for f in files if f.parent.name == args.holiday]
        if not files:
            print(f"❌  No prompts file found for holiday: {args.holiday}")
            sys.exit(1)

    print(f"Processing {len(files)} prompts file(s) …")
    total = 0
    for fp in files:
        print(f"\n{'─'*60}")
        print(f"📄  {fp.relative_to(REPO)}")
        n = process_file(
            fp,
            dry_run=args.dry_run,
            lyrics_only=args.lyrics_only,
            style_only=args.style_only,
            client=client,
        )
        total += n

    print(f"\n{'═'*60}")
    print(f"✅  Done. {total} variants updated across {len(files)} file(s).")


if __name__ == "__main__":
    main()
