#!/usr/bin/env python3
"""Open YouTube Studio to rename StateVerge Music 国语 channel (API cannot change title).

YouTube Data API returns ``channelTitleUpdateForbidden`` if you try to change
``brandingSettings.channel.title``. Description/keywords are updated via
``rebrand_music_zh_channel.py --apply``; the display name must be set in Studio.

Usage:
    python3 scripts/nyc_auto/open_music_zh_studio_rename.py
    python3 scripts/nyc_auto/open_music_zh_studio_rename.py --open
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

CHANNEL_ID = "UCeeXHRwdNaw59TPkNSrMGKQ"
STUDIO_DETAILS = f"https://studio.youtube.com/channel/{CHANNEL_ID}/editing/details"
STUDIO_PROFILE = f"https://studio.youtube.com/channel/{CHANNEL_ID}/editing/profile"
PROFILE_PATH = CODE_ROOT / "config" / "stateverge_music_zh_channel_profile.json"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--open", action="store_true", help="Open Studio + avatar in Finder.")
    args = ap.parse_args()

    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    target = str(profile.get("title") or "StateVerge Music 国语")
    avatar = (
        _REPO
        / "assets"
        / "branding"
        / "stateverge_music_zh_channel"
        / "stateverge_music_zh_avatar_800x800.png"
    )

    print("=== StateVerge Music 国语 — Studio rename ===")
    print(f"channel_id={CHANNEL_ID}")
    print(f"target_title={target}")
    print("")
    print("YouTube API cannot change the channel display name.")
    print("In Studio → Customization → Basic info:")
    print(f"  1. Name → change to: {target}")
    print("  2. Handle (@...) — optional, can keep current handle")
    print("  3. Profile picture → upload avatar if not done")
    print("  4. Click PUBLISH")
    print("")
    print(f"Studio URL: {STUDIO_DETAILS}")

    if args.open:
        subprocess.run(["open", STUDIO_DETAILS], check=False)
        subprocess.run(["open", STUDIO_PROFILE], check=False)
        if avatar.is_file():
            subprocess.run(["open", "-R", str(avatar)], check=False)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
