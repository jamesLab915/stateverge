"""Six-axis song differentiation for StateVerge Music (EN + ZH pipelines)."""
from __future__ import annotations

import random
from typing import Any

SINGERS = ("james_sv", "fiona_sv", "duet")
EMOTIONAL_ARCS = (
    "pain_to_rest",
    "numb_to_feeling",
    "doubt_to_quiet_faith",
    "loss_to_gratitude",
    "exhaustion_to_held",
)
SCENES = (
    "3am_city_below",
    "rush_hour_alone",
    "rain_car_tunnel",
    "dawn_skyline",
    "winter_street",
    "city_from_above",
)
TEXTURES = (
    "solo_piano",
    "guitar_distant_strings",
    "piano_soft_cello",
    "ambient_sparse_piano",
    "guitar_piano_faint_choir",
)
TEMPO_KEYS = (
    "60_am",
    "68_dm",
    "72_g",
    "76_e",
    "63_c",
)
LYRIC_FOCUSES = (
    "allowed_not_okay",
    "night_will_end",
    "rest_not_giving_up",
    "held_when_cannot_hold",
    "grief_is_love",
    "quiet_not_empty",
)

AXIS_KEYS = ("singer", "arc", "scene", "texture", "tempo_key", "focus")


def pick_six_axis_combo(*, seed: int) -> dict[str, str]:
    r = random.Random(seed)
    return {
        "singer": SINGERS[(seed // 1) % len(SINGERS)],
        "arc": EMOTIONAL_ARCS[(seed // 3) % len(EMOTIONAL_ARCS)],
        "scene": SCENES[(seed // 7) % len(SCENES)],
        "texture": TEXTURES[(seed // 11) % len(TEXTURES)],
        "tempo_key": TEMPO_KEYS[(seed // 13) % len(TEMPO_KEYS)],
        "focus": LYRIC_FOCUSES[(seed // 17) % len(LYRIC_FOCUSES)],
    }


def axis_diff_count(a: dict[str, Any], b: dict[str, Any]) -> int:
    diff = 0
    for key in AXIS_KEYS:
        if str(a.get(key) or "") != str(b.get(key) or ""):
            diff += 1
    return diff


def is_axis_diverse(
    pkg_axes: dict[str, Any],
    recent: list[dict[str, Any]],
    *,
    min_diff: int = 3,
    window: int = 24,
) -> tuple[bool, str]:
    """True when pkg differs from each recent entry on >= min_diff axes."""
    for row in recent[-window:]:
        other = row.get("differentiation_axes") or row.get("axes") or {}
        if not other:
            continue
        if axis_diff_count(pkg_axes, other) < min_diff:
            return False, f"axes_too_similar:{row.get('title') or row.get('track_id')}"
    return True, ""
