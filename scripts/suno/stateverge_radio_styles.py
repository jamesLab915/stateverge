"""StateVerge Radio — composable prompt variables from brand config."""
from __future__ import annotations

import json
from pathlib import Path

BRAND_FILE = Path(__file__).parent / "stateverge_radio_brand.json"

INFLUENCE_ROTATION = [
    "joyful_hymn",
    "warm_intimate",
    "story_ballad",
    "encouragement_pop",
    "acoustic_soft",
]

JOY_TWISTS = [
    "bright major-key hymn chorus with gentle joyful lift, {bpm} BPM",
    "light grateful acoustic strum, hopeful smile in the melody, {bpm} BPM",
    "soft piano hymn verse, cheerful uplifting chorus, {bpm} BPM",
    "warm sunrise hymn feel, peaceful joy not loud, {bpm} BPM",
]

MUSIC_TWISTS = [
    "soft piano and acoustic guitar, {bpm} BPM, intimate verse and memorable chorus",
    "gentle piano with warm ambient pads, {bpm} BPM, cinematic and calm",
    "acoustic guitar fingerpicking with soft strings, {bpm} BPM, healing atmosphere",
    "piano-led with light cello, {bpm} BPM, emotional but restrained",
    "sparse piano and subtle pad swells, {bpm} BPM, meditative and sincere",
    "acoustic guitar and soft Rhodes, {bpm} BPM, warm neo-hymn feel",
    "piano companion ballad, {bpm} BPM, reverent and peaceful",
    "gentle strummed guitar with piano chords, {bpm} BPM, uplifting chorus",
    "soft piano arpeggios and light strings, {bpm} BPM, long-form listening",
    "acoustic and piano duet, {bpm} BPM, authentic and unhurried",
    "warm piano with distant ambient texture, {bpm} BPM, cinematic hope",
    "minimal piano motif with soft guitar, {bpm} BPM, contemplative",
    "piano and nylon guitar, {bpm} BPM, graceful and encouraging",
    "soft grand piano with string bed, {bpm} BPM, professional production",
    "soft acoustic companion pop, {bpm} BPM, memorable hook, radio-ready mix",
    "gentle piano with gospel warmth, {bpm} BPM, soulful but calm",
    "piano and soft pad drones, {bpm} BPM, night listening session",
    "bright acoustic morning feel, {bpm} BPM, hopeful major key",
    "reflective piano mood, {bpm} BPM, minor lift in chorus",
    "sunrise piano swell, {bpm} BPM, triumphant but gentle ending",
]


def load_brand() -> dict:
    return json.loads(BRAND_FILE.read_text(encoding="utf-8"))


def bpm_for_index(index: int, brand: dict | None = None) -> int:
    brand = brand or load_brand()
    lo, hi = brand["production_base"]["bpm_range"]
    return lo + (index * 3) % (hi - lo + 1)


def influence_for_index(index: int, scene_key: str, brand: dict | None = None) -> str:
    brand = brand or load_brand()
    scene = brand["scene_variants"][scene_key]
    default = scene.get("default_influence", "warm_intimate")
    if index % 5 == 0:
        return default
    return INFLUENCE_ROTATION[index % len(INFLUENCE_ROTATION)]


def build_style_line(voice_key: str, influence_key: str, brand: dict | None = None) -> str:
    brand = brand or load_brand()
    voice = brand["voices"][voice_key]["id"]
    influence = brand["style_influences"][influence_key]["tags"]
    base = brand["production_base"]["style_prefix"]
    return f"{base}, {voice}, {influence}"


def build_prompt(
    voice_key: str,
    scene_key: str,
    *,
    index: int = 0,
    brand: dict | None = None,
) -> str:
    brand = brand or load_brand()
    voice_desc = brand["voices"][voice_key]["description"]
    scene = brand["scene_variants"][scene_key]["scene"]
    influence_key = influence_for_index(index, scene_key, brand)
    influence = brand["style_influences"][influence_key]["tags"]
    prod = brand["production_base"]
    foundation = brand["creative_foundation"]["prompt_clause"]
    joy = brand["joy_layer"]["prompt_clause"]
    bpm = bpm_for_index(index, brand)
    if index % 4 == 0:
        twist = JOY_TWISTS[index % len(JOY_TWISTS)].format(bpm=bpm)
    else:
        twist = MUSIC_TWISTS[index % len(MUSIC_TWISTS)].format(bpm=bpm)
    return (
        f"{voice_desc}, StateVerge Radio companion music, {foundation}, {scene}, "
        f"{influence}, {joy}, {prod['instruments']}, {twist}, "
        f"{prod['vocal_rules']}, English lyrics"
    )
