#!/usr/bin/env python3
"""Curate 4 core StateVerge Music EN YouTube playlists from the 300-song v2 library."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from album_scene_map import SCENE_LABELS, scene_playlist_id  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ALBUMS_JSON = REPO / "data" / "music_library" / "en_v2" / "albums_en.json"
LEDGER = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/ledger/mv_publish_ledger.json")
OUT_DIR = REPO / "data" / "youtube_music_en_playlists"
CONFIG_OUT = REPO / "config" / "stateverge_music_en_playlists_v2.json"

PLAYLIST_SPECS: list[dict[str, Any]] = [
    {
        "id": "healing_grace_tired_soul",
        "slug": "healing-grace",
        "scene": "healing_grace",
        "youtube_title": "Healing Grace · 20 Quiet Songs for Rest",
        "voice_target": {"James-SV": 10, "Fiona-SV": 10},
        "album_priority": [
            "james_sv_v2_grace_carries_you",
            "fiona_sv_v2_grace_carries_you",
            "james_sv_v2_harbor_light",
            "fiona_sv_v2_harbor_light",
        ],
        "description": """For the moments when even rest feels heavy.

20 original songs from StateVerge Music —
faith-touched companion music for people walking through hard seasons.
Sung by James-SV (baritone) and Fiona-SV (soprano).
Filmed across the real streets of New York.

This is not lofi. This is not background noise.
This is music to sit with you when nothing else fits.

For: rest · sleep · grief · burnout · long quiet evenings

More from StateVerge Music →
quiet songs for heavy seasons""",
        "tags": "SleepMusic,RestMusic,PeacefulMusic,HealingMusic,QuietSongs,StateVergeMusic,JamesSV,FionaSV,FaithMusic,OriginalMusic",
        "thumbnail_mood": "warm_amber_harbor",
    },
    {
        "id": "city_lights_faith_nyc",
        "slug": "city-lights",
        "scene": "city_night",
        "youtube_title": "City Lights of Faith · Quiet NYC Nights · 20 Sleep Songs",
        "voice_target": {"James-SV": 10, "Fiona-SV": 10},
        "album_priority": [
            "james_sv_v2_city_lights",
            "james_sv_v2_midnight_prayer",
            "james_sv_v2_dawn_embers",
            "fiona_sv_v2_midnight_prayer",
        ],
        "description": """The city is still moving. You're allowed to be still.

20 original songs filmed across New York at night.
For the hours when the lights below your window are the only company —
and you need music that doesn't ask anything of you.

Sung by James-SV and Fiona-SV.
Real footage from Manhattan, Hoboken, and the Hudson at night.

🎧 For: sleep · late nights · insomnia · city living · quiet rest

More from StateVerge Music →
quiet songs for heavy seasons""",
        "tags": "SleepMusic,NYCMusic,LateNightMusic,PeacefulMusic,InsomniaMusic,StateVergeMusic,NightMusic,FaithMusic,QuietMusic,CityNights",
        "thumbnail_mood": "cool_blue_skyline",
    },
    {
        "id": "still_waters_peace",
        "slug": "still-waters",
        "scene": "still_waters",
        "youtube_title": "Still Waters · 20 Songs for Letting Go and Rest",
        "voice_target": {"James-SV": 10, "Fiona-SV": 10},
        "album_priority": [
            "james_sv_v2_still_waters",
            "fiona_sv_v2_river_peace",
            "james_sv_v2_river_peace",
        ],
        "description": """Not every hard season ends in a breakthrough.
Sometimes it just ends in peace.

20 original songs about stillness, surrender,
and the kind of quiet that comes after you stop fighting.

Sung by James-SV and Fiona-SV.
Filmed by the rivers, ferries, and harbors of New York.

For: rest · prayer · letting go · grief · the end of a hard season

More from StateVerge Music →
quiet songs for heavy seasons""",
        "tags": "PeacefulMusic,RestMusic,SleepMusic,PrayerMusic,LettingGo,StateVergeMusic,StillWaters,FaithMusic,JamesSV,FionaSV",
        "thumbnail_mood": "river_mist_blue",
    },
    {
        "id": "open_road_long_drive",
        "slug": "open-road",
        "scene": "light_ahead",
        "youtube_title": "Open Road · 20 Quiet Songs for the Long Drive",
        "voice_target": {"James-SV": 10, "Fiona-SV": 10},
        "album_priority": [
            "james_sv_v2_open_road",
            "fiona_sv_v2_open_road",
            "fiona_sv_v2_light_ahead",
            "fiona_sv_v2_dawn_embers",
        ],
        "description": """For the long drives — the ones with no destination,
and the ones you took to get away from yourself.

20 original songs about going forward, sunrise, and the road ahead.
Faith-touched but never preachy.

Sung by James-SV and Fiona-SV.
Filmed on real American roads, NYC bridges, and the harbor at dawn.

For: long drives · solo road trips · morning commute · early runs

More from StateVerge Music →
quiet songs for heavy seasons""",
        "tags": "DrivingMusic,RoadTripMusic,MorningMusic,PeacefulMusic,StateVergeMusic,JamesSV,FionaSV,FaithMusic,QuietMusic,SoloRoadTrip",
        "thumbnail_mood": "sunrise_gold_road",
    },
]


def load_songs() -> list[dict[str, Any]]:
    data = json.loads(ALBUMS_JSON.read_text(encoding="utf-8"))
    return list(data.get("songs_flat") or [])


def load_youtube_index() -> dict[str, str]:
    out: dict[str, str] = {}
    if not LEDGER.is_file():
        return out
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    for row in (data.get("entries") or {}).values():
        title = str(row.get("song_title") or row.get("public_title") or "").strip()
        vid = str(row.get("youtube_video_id") or "").strip()
        if title and vid:
            out[title] = vid
    return out


def score_song(song: dict[str, Any], spec: dict[str, Any]) -> float:
    if song.get("scene") != spec.get("scene"):
        return -1e9
    score = 0.0
    ap = spec.get("album_priority") or []
    cat = song.get("category") or ""
    if cat in ap:
        score += (len(ap) - ap.index(cat)) * 10
    return score


def pick_playlist_songs(
    songs: list[dict[str, Any]],
    spec: dict[str, Any],
    *,
    used_ids: set[str],
) -> list[dict[str, Any]]:
    candidates = [
        s
        for s in songs
        if s.get("scene") == spec["scene"] and s.get("song_id") not in used_ids
    ]
    voice_target = dict(spec.get("voice_target") or {})
    voice_count = {k: 0 for k in voice_target}
    picked: list[dict[str, Any]] = []

    def voice_ok(s: dict[str, Any]) -> bool:
        v = s.get("voice") or "James-SV"
        if v not in voice_target:
            return True
        return voice_count[v] < voice_target[v]

    ranked = sorted(candidates, key=lambda s: score_song(s, spec), reverse=True)
    for s in ranked:
        if len(picked) >= 20:
            break
        if not voice_ok(s):
            continue
        if score_song(s, spec) < 0:
            continue
        picked.append(s)
        v = s.get("voice") or "James-SV"
        if v in voice_count:
            voice_count[v] += 1

    for s in ranked:
        if len(picked) >= 20:
            break
        if s in picked:
            continue
        if score_song(s, spec) < 0:
            continue
        picked.append(s)

    return picked[:20]


def main() -> None:
    if not ALBUMS_JSON.is_file():
        raise SystemExit(f"Run build_albums_en.py first — missing {ALBUMS_JSON}")

    songs = load_songs()
    yt = load_youtube_index()
    used: set[str] = set()
    playlists: list[dict[str, Any]] = []

    for spec in PLAYLIST_SPECS:
        picked = pick_playlist_songs(songs, spec, used_ids=used)
        for s in picked:
            used.add(str(s.get("song_id")))
        tracks = []
        for i, s in enumerate(picked, 1):
            vid = yt.get(s["title"], "")
            tracks.append(
                {
                    "position": i,
                    "song_id": s.get("song_id"),
                    "title": s["title"],
                    "category": s.get("category"),
                    "album_title": s.get("album_title"),
                    "scene": s.get("scene"),
                    "scene_label": SCENE_LABELS.get(s.get("scene", ""), ""),
                    "voice": s.get("voice"),
                    "audio_path": s.get("audio_path"),
                    "youtube_video_id": vid,
                    "youtube_url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                    "mv_ready": bool(vid),
                }
            )
        voice_actual: dict[str, int] = {}
        for t in tracks:
            voice_actual[t["voice"]] = voice_actual.get(t["voice"], 0) + 1
        playlists.append(
            {
                "id": spec["id"],
                "slug": spec["slug"],
                "scene": spec["scene"],
                "youtube_title": spec["youtube_title"],
                "voice_target": spec["voice_target"],
                "voice_actual": voice_actual,
                "mv_ready_count": sum(1 for t in tracks if t["mv_ready"]),
                "description": spec["description"],
                "tags": spec["tags"],
                "thumbnail_mood": spec["thumbnail_mood"],
                "tracks": tracks,
            }
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    curated_path = OUT_DIR / "curated_playlists_v2.json"
    payload = {
        "version": "stateverge_music_en_playlists_v2",
        "channel": "StateVerge Music",
        "brand": "quiet songs for heavy seasons",
        "total_unique_songs": len(used),
        "remaining_for_daily_publish": 300 - len(used),
        "playlists": playlists,
    }
    curated_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    CONFIG_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Curated 4 playlists → {curated_path}")
    for pl in playlists:
        print(
            f"  {pl['youtube_title'][:40]}…: {len(pl['tracks'])} tracks, "
            f"MV ready {pl['mv_ready_count']}/20, voice {pl['voice_actual']}"
        )


if __name__ == "__main__":
    main()
