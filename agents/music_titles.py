"""Generate song titles and YouTube title templates for StateVerge Light."""
from __future__ import annotations

import random
import re
from pathlib import Path

TITLE_POOL = [
    "City Lights",
    "Keep Walking",
    "One More Day",
    "Still Here",
    "Brighter Tomorrow",
    "Hold On",
    "Quiet Faith",
    "After The Rain",
    "New Beginning",
    "Grace In Motion",
    "When The City Sleeps",
    "Ocean Of Grace",
    "Almost Home",
    "Not Over Yet",
    "Morning Light",
    "Soft Horizon",
    "Gentle Steps",
    "Night Harbor",
    "Open Road",
    "Quiet Heart",
]

YOUTUBE_TEMPLATES = [
    "{song_title} | Original Healing Music | StateVerge Light",
    "{song_title} | Gentle Music for Quiet Minds",
    "{song_title} | Peaceful Night Music | Original Song",
]

MIX_30M_TITLES = [
    "30 Minutes of Gentle Healing Music | StateVerge Light",
    "Peaceful NYC Night Music Mix | 30 Minutes",
    "Gentle Songs for Quiet Minds | 30 Min Mix",
    "Manhattan Night Healing Music | 30 Minutes",
]

SLEEP_2H_TITLES = [
    "2 Hours of Peaceful Healing Music | StateVerge Light",
    "NYC Night Sleep Music | 2 Hours",
    "Gentle Piano and Vocal Music for Rest | 2 Hours",
    "Quiet Music for Sleep, Prayer and Study | 2 Hours",
]


def slugify(title: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", title.strip().lower())
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:80] or "untitled"


def title_from_filename(path: Path) -> str | None:
    stem = path.stem
    if stem.startswith("._"):
        return None
    # Strip common album prefixes
    for prefix in ("fiona_sv_", "james_sv_", "zhang_ziwei_album_01_sanchongdaiji_"):
        if stem.lower().startswith(prefix):
            rest = stem[len(prefix) :]
            if rest.isdigit():
                return None
            stem = rest
            break
    stem = re.sub(r"^\d{3}_?", "", stem)
    stem = stem.replace("_", " ").replace("-", " ")
    words = [w for w in stem.split() if w and not w.isdigit()]
    if not words:
        return None
    # Title-case English words; keep Chinese as-is
    titled = []
    for w in words:
        if re.search(r"[\u4e00-\u9fff]", w):
            titled.append(w)
        else:
            titled.append(w.capitalize() if w.islower() else w)
    return " ".join(titled)[:64]


def pick_song_title(music_path: Path, *, rng: random.Random | None = None) -> str:
    r = rng or random.Random()
    from_name = title_from_filename(music_path)
    if from_name and len(from_name) >= 3:
        return from_name
    return r.choice(TITLE_POOL)


def youtube_title(song_title: str, *, rng: random.Random | None = None) -> str:
    r = rng or random.Random()
    tpl = r.choice(YOUTUBE_TEMPLATES)
    return tpl.format(song_title=song_title)


def mix_title(*, duration_label: str = "30m", rng: random.Random | None = None) -> str:
    r = rng or random.Random()
    if duration_label in ("2h", "sleep_2h", "sleep"):
        return r.choice(SLEEP_2H_TITLES)
    return r.choice(MIX_30M_TITLES)


def mix_slug(title: str) -> str:
    return slugify(title)
