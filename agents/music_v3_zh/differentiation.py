"""Random differentiation: emotion × scene × vocal × music."""
from __future__ import annotations

import random
from typing import Any

from agents.music_v3_zh.constants import (
    EMOTIONS,
    GENRES,
    MUSIC_STYLES,
    SCENES,
    SCENE_ZH,
    VOCALS,
)
from agents.music_differentiation_axes import pick_six_axis_combo


def pick_combo(
    *,
    genre: str | None = None,
    seed: int | None = None,
    slot: int | None = None,
) -> dict[str, str]:
    s = seed if seed is not None else (slot or 0)
    r = random.Random(s)
    gid = (genre or GENRES[s % len(GENRES)]).strip().lower()
    if gid not in GENRES:
        gid = GENRES[s % len(GENRES)]

    emotion = EMOTIONS[(s // 3) % len(EMOTIONS)]
    scene = SCENES[(s // 11) % len(SCENES)]
    vocal = VOCALS[(s // 17) % len(VOCALS)]
    music = MUSIC_STYLES[(s // 23) % len(MUSIC_STYLES)]

    # Genre-appropriate bias with deterministic offset
    if gid in ("worship", "healing", "inspirational"):
        pool = ("hopeful", "peaceful", "grateful", "healing", "uplifting")
        emotion = pool[(s // 5) % len(pool)]
    elif gid in ("sad_love", "breakup", "missing_you"):
        pool = ("heartbroken", "nostalgic", "lonely", "reflective", "romantic")
        emotion = pool[(s // 7) % len(pool)]
    elif gid == "night_drive":
        scene = SCENES[(s // 13) % len(("empty_highway", "midnight_city", "rooftop_night", "city_after_rain"))]
        music = MUSIC_STYLES[(s // 19) % len(("cinematic", "soft_rock", "ambient", "lo_fi"))]

    artist_key = "fiona_sv" if vocal in ("female_soft", "female_breathy") else "james_sv"
    if vocal == "duet":
        artist_key = ("fiona_sv", "james_sv")[(s // 29) % 2]

    return {
        "genre": gid,
        "emotion": emotion,
        "scene": scene,
        "scene_zh": SCENE_ZH.get(scene, scene),
        "vocal": vocal,
        "music_style": music,
        "artist_key": artist_key,
        "differentiation_axes": pick_six_axis_combo(seed=s),
    }
