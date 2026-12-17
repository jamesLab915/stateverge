#!/usr/bin/env python3
"""Open YouTube Studio to rename StateVerge Public Domain Classic (API cannot change title).

Description/keywords/banner: ``rebrand_public_domain_classic_channel.py --apply``
Display name + avatar: Studio only.

    python3 scripts/nyc_auto/open_pd_classic_studio_rename.py --open
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO = _SCRIPT_DIR.parents[1]
for p in (_SCRIPT_DIR.parent, _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stateverge_paths import CODE_ROOT  # noqa: E402

PROFILE_PATH = CODE_ROOT / "config" / "stateverge_public_domain_classic_channel_profile.json"
AVATAR = (
    _REPO
    / "assets"
    / "branding"
    / "stateverge_public_domain_classic_channel"
    / "stateverge_pd_classic_avatar_800x800.png"
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--open", action="store_true", help="Open Studio + avatar in Finder.")
    args = ap.parse_args()

    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    cid = str(profile.get("youtube_channel_id") or "").strip()
    target = str(profile.get("title") or "StateVerge Public Domain Classic")
    studio = f"https://studio.youtube.com/channel/{cid}/editing/details"

    print("=== StateVerge Public Domain Classic — Studio rename ===")
    print(f"channel_id={cid}")
    print(f"target_title={target}")
    print("")
    print("In Studio → Customization → Basic info:")
    print(f"  1. Name → {target}")
    print(f"  2. Profile picture → {AVATAR}")
    print("  3. Click PUBLISH")
    print(f"\nStudio URL: {studio}")

    if args.open:
        subprocess.run(["open", studio], check=False)
        if AVATAR.is_file():
            subprocess.run(["open", "-R", str(AVATAR)], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
