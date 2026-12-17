#!/usr/bin/env python3
"""
Move the 1,269 loose mp3 files in 02_ambient_deep_focus/ root into
the correct category subfolders based on title keywords.

Categories (matching classify_deep_focus.py logic):
  01_ambient_atmospheric
  02_cinematic_orchestral
  03_piano_meditative
  04_lo_fi_chill
  05_electronic_atmospheric
  06_nature_soundscape
  07_worship_spiritual
  08_jazz_lounge
  09_vocal_pop
  00_other
"""
from __future__ import annotations
import re
import shutil
from pathlib import Path

AMBIENT_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/02_ambient_deep_focus")

CATEGORY_RULES: list[tuple[str, list[str]]] = [
    ("07_worship_spiritual",    ["worship", "prayer", "sacred", "hymn", "gospel", "faith", "hallelujah", "grace", "psalm", "spirit"]),
    ("08_jazz_lounge",          ["jazz", "lounge", "swing", "bossa", "blues", "late night jazz"]),
    ("09_vocal_pop",            ["vocal", "pop", "song", "indie", "folk", "singer"]),
    ("03_piano_meditative",     ["piano", "meditat", "contemplat", "still", "quiet", "calm", "gentle", "soft"]),
    ("06_nature_soundscape",    ["nature", "rain", "ocean", "forest", "river", "water", "bird", "wind", "field"]),
    ("04_lo_fi_chill",          ["lo-fi", "lofi", "lo fi", "chill", "study", "bedroom", "vinyl", "hip hop", "hiphop"]),
    ("05_electronic_atmospheric",["electronic", "synth", "ambient techno", "deep house", "drone", "pad", "arp", "modular"]),
    ("02_cinematic_orchestral", ["orchestral", "cinematic", "epic", "score", "strings", "brass", "horn", "symphony", "triumphant", "dramatic"]),
    ("01_ambient_atmospheric",  ["ambient", "atmospheric", "drift", "float", "ethereal", "space", "texture", "soundscape", "minimal", "meditation", "sleep", "rest", "peace"]),
]


def classify(filename: str) -> str:
    name = filename.lower().replace("_", " ").replace("-", " ")
    # strip leading 4-digit number prefix
    name = re.sub(r"^\d{4}\s+", "", name)
    name = name.replace(".mp3", "")

    for category, keywords in CATEGORY_RULES:
        for kw in keywords:
            if kw in name:
                return category
    return "00_other"


def main() -> None:
    loose = sorted(
        f for f in AMBIENT_ROOT.iterdir()
        if f.is_file() and f.suffix.lower() == ".mp3" and not f.name.startswith("._")
    )
    print(f"Loose files to classify: {len(loose)}")

    counts: dict[str, int] = {}

    for mp3 in loose:
        cat = classify(mp3.name)
        dest_dir = AMBIENT_ROOT / cat
        dest_dir.mkdir(exist_ok=True)

        dest = dest_dir / mp3.name
        if dest.exists():
            stem, suf = mp3.stem, mp3.suffix
            i = 1
            while dest.exists():
                dest = dest_dir / f"{stem}_{i:02d}{suf}"
                i += 1

        shutil.move(str(mp3), str(dest))
        counts[cat] = counts.get(cat, 0) + 1

    print("\n=== Classification results ===")
    for cat, n in sorted(counts.items()):
        total_in_folder = sum(
            1 for f in (AMBIENT_ROOT / cat).glob("*.mp3") if not f.name.startswith("._")
        )
        print(f"  {cat}: +{n} new  (total now: {total_in_folder})")

    remaining_loose = sum(
        1 for f in AMBIENT_ROOT.iterdir()
        if f.is_file() and f.suffix.lower() == ".mp3" and not f.name.startswith("._")
    )
    print(f"\nLoose files remaining in root: {remaining_loose}")


if __name__ == "__main__":
    main()
