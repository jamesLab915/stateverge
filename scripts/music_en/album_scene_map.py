"""Album category → scene / voice mapping for StateVerge Music EN v2 (300 songs)."""
from __future__ import annotations

from typing import Any

# Mirrors scripts/suno/build_stateverge_v2_batch.py V2_ALBUMS
ALBUM_META: dict[str, dict[str, str]] = {
    "james_sv_v2_grace_carries_you": {"scene": "healing_grace", "voice": "James-SV", "album_title": "Grace Carries You"},
    "james_sv_v2_city_lights": {"scene": "city_night", "voice": "James-SV", "album_title": "City Lights of Faith"},
    "james_sv_v2_still_waters": {"scene": "still_waters", "voice": "James-SV", "album_title": "Still Waters"},
    "fiona_sv_v2_grace_carries_you": {"scene": "healing_grace", "voice": "Fiona-SV", "album_title": "Grace Carries You"},
    "fiona_sv_v2_light_ahead": {"scene": "light_ahead", "voice": "Fiona-SV", "album_title": "Light Ahead"},
    "james_sv_v2_harbor_light": {"scene": "healing_grace", "voice": "James-SV", "album_title": "Harbor Light"},
    "james_sv_v2_open_road": {"scene": "light_ahead", "voice": "James-SV", "album_title": "Open Road"},
    "james_sv_v2_midnight_prayer": {"scene": "city_night", "voice": "James-SV", "album_title": "Midnight Prayer"},
    "james_sv_v2_river_peace": {"scene": "still_waters", "voice": "James-SV", "album_title": "River Peace"},
    "james_sv_v2_dawn_embers": {"scene": "city_night", "voice": "James-SV", "album_title": "Dawn Embers"},
    "fiona_sv_v2_harbor_light": {"scene": "healing_grace", "voice": "Fiona-SV", "album_title": "Harbor Light"},
    "fiona_sv_v2_open_road": {"scene": "light_ahead", "voice": "Fiona-SV", "album_title": "Open Road"},
    "fiona_sv_v2_midnight_prayer": {"scene": "city_night", "voice": "Fiona-SV", "album_title": "Midnight Prayer"},
    "fiona_sv_v2_river_peace": {"scene": "still_waters", "voice": "Fiona-SV", "album_title": "River Peace"},
    "fiona_sv_v2_dawn_embers": {"scene": "light_ahead", "voice": "Fiona-SV", "album_title": "Dawn Embers"},
}

SCENE_LABELS: dict[str, str] = {
    "healing_grace": "Healing Grace",
    "city_night": "City Lights of Faith",
    "still_waters": "Still Waters",
    "light_ahead": "Open Road",
}

SCENE_NYC_LOCATIONS: dict[str, str] = {
    "healing_grace": "the quiet streets and harbor lights of New York",
    "city_night": "Manhattan, Hoboken, and the Hudson at night",
    "still_waters": "the rivers, ferries, and harbors of New York",
    "light_ahead": "NYC bridges, tunnels, and the Hudson at dawn",
}


def album_scene(category: str) -> str:
    return ALBUM_META.get(category, {}).get("scene") or "healing_grace"


def album_voice(category: str) -> str:
    return ALBUM_META.get(category, {}).get("voice") or "James-SV"


def scene_playlist_id(scene: str) -> str:
    return {
        "healing_grace": "healing_grace_tired_soul",
        "city_night": "city_lights_faith_nyc",
        "still_waters": "still_waters_peace",
        "light_ahead": "open_road_long_drive",
    }.get(scene, "healing_grace_tired_soul")
