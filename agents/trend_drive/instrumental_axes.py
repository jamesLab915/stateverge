"""Six-axis differentiation for Trend Drive instrumental tracks (phonk / drive / ambient)."""

from __future__ import annotations

import random
from typing import Any

# ── Axis pools (phonk highway + night drive) ───────────────────────────────────

HOOK_TYPES = (
    "cowbell_lead",
    "synth_stab_hook",
    "brass_hit_sample",
    "detuned_piano_riff",
    "reverse_cymbal_drop",
    "whistle_melody",
    "gritty_saw_lead",
    "muted_guitar_chop",
    "vinyl_scratch_hook",
    "glassy_pluck_melody",
    "distorted_vocal_chop",
    "tape_stop_hit",
)

BASS_TEXTURES = (
    "distorted_808_slides",
    "sub_rumble_sustain",
    "808_glide_staccato",
    "reese_bass_wobble",
    "filtered_sub_pulses",
    "808_clip_crunch",
    "deep_sine_sub",
    "detuned_808_layers",
    "fm_bass_grit",
    "sidechain_sub_thump",
    "octave_808_stack",
    "mono_sub_drone",
)

ENERGY_PROFILES = (
    "controlled_aggression",
    "hypnotic_groove",
    "slow_burn_build",
    "full_throttle_drive",
    "minimal_tension",
    "stop_start_punch",
    "rolling_momentum",
    "late_night_haze",
    "pulse_ride_groove",
    "dark_cinematic_swell",
    "stripped_drum_forward",
    "euphoric_lane_chase",
)

SCENE_MOODS = (
    "empty_highway",
    "tunnel_reverb",
    "bridge_lights",
    "ferry_deck_night",
    "skyline_overlook",
    "rain_wet_asphalt",
    "industrial_wharf",
    "elevated_ramp",
    "harbor_reflection",
    "midtown_overpass",
    "coastal_route",
    "warehouse_district",
)

ARRANGEMENT_FOCUSES = (
    "seamless_loop_hook",
    "intro_build_drop",
    "layered_second_half",
    "stripped_verse_full_chorus",
    "filter_sweep_transitions",
    "breakdown_then_return",
    "steady_groove_no_drop",
    "fade_ready_outro",
    "call_response_hook",
    "double_drop_structure",
    "ambient_intro_groove",
    "stutter_edit_hook",
)

BPM_BANDS = (
    (130, 132),
    (132, 134),
    (134, 136),
    (136, 138),
    (138, 140),
    (140, 142),
    (142, 144),
    (144, 146),
    (146, 148),
    (148, 150),
    (131, 135),
    (137, 141),
)

# Song title building blocks (YouTube AI phonk naming research)
TITLE_PREFIX = (
    "Blacktop",
    "Neon",
    "Steel",
    "Asphalt",
    "Chrome",
    "Midnight",
    "Concrete",
    "Diesel",
    "Shadow",
    "Voltage",
    "Overpass",
    "Horizon",
    "Beltway",
    "Tunnel",
    "Harbor",
    "Skyline",
    "Mercury",
    "Obsidian",
    "Carbon",
    "Pulse",
)

TITLE_SUFFIX = (
    "Ritual",
    "Replay",
    "Circuit",
    "Drift",
    "Signal",
    "Grip",
    "Flow",
    "Chase",
    "Echo",
    "Lane",
    "Rush",
    "Glide",
    "Voltage",
    "Run",
    "Pulse",
    "Current",
    "Frame",
    "Shift",
    "Arc",
    "Line",
)

AXIS_KEYS = ("hook", "bass", "energy", "scene", "arrangement", "bpm_band")


def _bpm_band_label(lo: int, hi: int) -> str:
    return f"{lo}-{hi}"


def pick_instrumental_axes(*, seed: int, slot: int | None = None) -> dict[str, Any]:
    """Deterministic six-axis combo for one catalog slot."""
    idx = slot if slot is not None else seed
    r = random.Random(seed)
    bpm_lo, bpm_hi = BPM_BANDS[idx % len(BPM_BANDS)]
    bpm = r.randint(bpm_lo, bpm_hi)
    return {
        "hook": HOOK_TYPES[idx % len(HOOK_TYPES)],
        "bass": BASS_TEXTURES[(idx // 2) % len(BASS_TEXTURES)],
        "energy": ENERGY_PROFILES[(idx // 3) % len(ENERGY_PROFILES)],
        "scene": SCENE_MOODS[(idx // 5) % len(SCENE_MOODS)],
        "arrangement": ARRANGEMENT_FOCUSES[(idx // 7) % len(ARRANGEMENT_FOCUSES)],
        "bpm_band": _bpm_band_label(bpm_lo, bpm_hi),
        "bpm": bpm,
    }


def axis_diff_count(a: dict[str, Any], b: dict[str, Any]) -> int:
    diff = 0
    for key in AXIS_KEYS:
        if str(a.get(key) or "") != str(b.get(key) or ""):
            diff += 1
    return diff


def is_fully_differentiated(
    axes: dict[str, Any],
    existing: list[dict[str, Any]],
    *,
    min_diff: int = 5,
) -> bool:
    """True when combo is novel and differs strongly from every prior track."""
    fp = combo_fingerprint(axes)
    for row in existing:
        other = row.get("differentiation_axes") or row
        if combo_fingerprint(other) == fp:
            return False
        if axis_diff_count(axes, other) < min_diff:
            return False
    return True


def combo_fingerprint(axes: dict[str, Any]) -> str:
    return "|".join(str(axes.get(k) or "") for k in AXIS_KEYS)


def song_title_for_slot(slot: int, *, used: set[str] | None = None) -> str:
    """Unique abstract-compound title (Blacktop Ritual style)."""
    used = used or set()
    for offset in range(len(TITLE_PREFIX) * len(TITLE_SUFFIX)):
        i = (slot + offset) % len(TITLE_PREFIX)
        j = (slot * 3 + offset) % len(TITLE_SUFFIX)
        title = f"{TITLE_PREFIX[i]} {TITLE_SUFFIX[j]}"
        key = title.lower()
        if key not in used:
            used.add(key)
            return title
    return f"Night Drive {slot:03d}"


def axes_to_suno_prompt(axes: dict[str, Any], *, genre: str = "phonk") -> tuple[str, str]:
    """Return (style_tags, full_prompt) from axis combo."""
    bpm = int(axes.get("bpm") or 140)
    hook = str(axes.get("hook") or "").replace("_", " ")
    bass = str(axes.get("bass") or "").replace("_", " ")
    energy = str(axes.get("energy") or "").replace("_", " ")
    scene = str(axes.get("scene") or "").replace("_", " ")
    arr = str(axes.get("arrangement") or "").replace("_", " ")

    style = (
        f"{genre}, drift phonk, instrumental, no vocals, {bpm} BPM, "
        f"{hook}, {bass}, {energy}"
    )
    prompt = (
        f"dark {genre} instrumental, {scene} mood, {hook} as main hook, "
        f"{bass}, {energy} energy, {arr}, {bpm} BPM, no vocals, "
        "seamless loop friendly, extended arrangement 3-4 minutes, no abrupt ending"
    )
    return style[:200], prompt[:480]
