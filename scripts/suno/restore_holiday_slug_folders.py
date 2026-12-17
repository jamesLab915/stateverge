#!/usr/bin/env python3
"""
Restore holiday songs to the flat variant-slug folder structure that the
automation system expects:

  INBOX/{variant_slug}/*.mp3

The consolidation script moved them to:
  INBOX/01_holiday/{holiday}/{style}/*.mp3

This script reverses that — moves files back to the correct slug folders
and removes the now-empty 01_holiday hierarchy.
"""
from __future__ import annotations
import shutil
from pathlib import Path

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")

# Maps (holiday, style_folder_name) → variant_slug
RESTORE_MAP: dict[tuple[str, str], str] = {
    ("christmas",    "orchestral"):                "christmas_a_orchestral",
    ("christmas",    "gospel_pop"):                "christmas_b_gospel_pop",
    ("christmas",    "solo_piano_ambient"):         "christmas_c_solo_piano_ambient",
    ("thanksgiving", "americana_folk"):             "thanksgiving_a_americana_folk",
    ("thanksgiving", "soul_gospel"):                "thanksgiving_b_soul_gospel",
    ("thanksgiving", "meditative_piano"):           "thanksgiving_c_meditative_piano",
    ("new_year",     "epic_cinematic"):             "new_year_a_epic_cinematic",
    ("new_year",     "reflective_acoustic"):        "new_year_b_reflective_acoustic",
    ("new_year",     "electronic_atmospheric"):     "new_year_c_electronic_atmospheric",
    ("valentines",   "late_night_jazz"):            "valentines_a_late_night_jazz",
    ("valentines",   "contemporary_pop_ballad"):    "valentines_b_contemporary_pop_ballad",
    ("valentines",   "rb_soul"):                    "valentines_c_rb_soul",
    ("easter",       "sacred_choral"):              "easter_a_sacred_choral",
    ("easter",       "indie_folk_spring"):          "easter_b_indie_folk_spring",
    ("halloween",    "cinematic_horror_orchestral"):"halloween_a_cinematic_horror_orchestral",
    ("summer",       "tropical_pop"):               "summer_a_tropical_pop",
    ("summer",       "chillwave_lo_fi"):            "summer_b_chillwave_lo_fi",
    ("summer",       "worship_outdoor"):            "summer_c_worship_outdoor",
    ("autumn",       "cinematic_piano_strings"):    "autumn_a_cinematic_piano_strings",
    ("independence_day", "patriotic_orchestral"):   "independence_day_a_patriotic_orchestral",
    ("winter",       "orchestral_snowscape"):       "winter_a_orchestral_snowscape",
}


def main() -> None:
    holiday_root = INBOX / "01_holiday"
    if not holiday_root.exists():
        print("01_holiday folder not found — nothing to do.")
        return

    total_moved = 0

    for (holiday, style), slug in RESTORE_MAP.items():
        src_dir = holiday_root / holiday / style
        if not src_dir.exists():
            continue

        dest_dir = INBOX / slug
        dest_dir.mkdir(parents=True, exist_ok=True)

        mp3s = sorted(f for f in src_dir.iterdir()
                      if f.is_file() and f.suffix.lower() == ".mp3" and not f.name.startswith("._"))

        moved = 0
        for mp3 in mp3s:
            dest = dest_dir / mp3.name
            if dest.exists():
                # avoid overwriting; append suffix
                stem, suf = mp3.stem, mp3.suffix
                i = 1
                while dest.exists():
                    dest = dest_dir / f"{stem}_{i:02d}{suf}"
                    i += 1
            shutil.move(str(mp3), str(dest))
            moved += 1

        print(f"  {holiday}/{style} → {slug}/  ({moved} files)")
        total_moved += moved

        # Remove empty src dirs
        try:
            src_dir.rmdir()
        except OSError:
            pass

    # Clean up empty holiday_root subdirs
    for holiday_dir in sorted(holiday_root.iterdir()):
        if holiday_dir.is_dir():
            try:
                holiday_dir.rmdir()
            except OSError:
                pass

    # Remove 01_holiday if now empty
    try:
        holiday_root.rmdir()
        print(f"\n01_holiday/ removed (now empty)")
    except OSError:
        remaining = list(holiday_root.rglob("*"))
        print(f"\n01_holiday/ NOT removed — {len(remaining)} items remain:")
        for r in remaining[:10]:
            print(f"  {r.relative_to(INBOX)}")

    print(f"\nTotal moved: {total_moved} songs")
    print("\n=== Final slug folder counts ===")
    all_slugs = sorted(set(RESTORE_MAP.values()))
    for slug in all_slugs:
        d = INBOX / slug
        if d.exists():
            n = sum(1 for f in d.glob("*.mp3") if not f.name.startswith("._"))
            status = "OK" if n >= 12 else "LOW"
            print(f"  [{status}] {slug}: {n} songs")
        else:
            print(f"  [MISSING] {slug}")


if __name__ == "__main__":
    main()
