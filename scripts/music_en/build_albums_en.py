#!/usr/bin/env python3
"""Build albums_en.json — 300 EN v2 tracks with audio paths and catalog metadata."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from album_scene_map import ALBUM_META, SCENE_LABELS, album_scene, album_voice

REPO = Path(__file__).resolve().parents[2]
CATALOG = REPO / "scripts" / "suno" / "stateverge_vocal_albums_v2.json"
AUDIO_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")
OUT = REPO / "data" / "music_library" / "en_v2" / "albums_en.json"
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".flac", ".aac"}

# --- EN supplement (wave 1: new distinct songs for thin emotion buckets) ---
SUPP_CATALOG = REPO / "scripts" / "suno" / "stateverge_en_supplement_catalog.json"
# --- Sia-style supplement (4 emotive-pop 风格 albums x 10) ---
SIA_CATALOG = REPO / "scripts" / "suno" / "stateverge_sia_supplement_catalog.json"
# --- Gothic worship dark-hymn supplement (8 titles) ---
GOTHIC_CATALOG = REPO / "scripts" / "suno" / "stateverge_gothic_worship_supplement_catalog.json"
_SUNO_DIR = REPO / "scripts" / "suno"
if str(_SUNO_DIR) not in sys.path:
    sys.path.insert(0, str(_SUNO_DIR))
_VOICE_DISPLAY = {"james_sv": "James-SV", "fiona_sv": "Fiona-SV"}


def _supplement_album_meta() -> dict[str, dict[str, str]]:
    """category -> {scene, voice, album_title} for supplement albums (if present)."""
    try:
        from en_supplement_themes import SUPP_ALBUMS  # type: ignore
    except Exception:
        return {}
    meta: dict[str, dict[str, str]] = {}
    for a in SUPP_ALBUMS:
        meta[str(a["category"])] = {
            "scene": str(a.get("scene") or "healing_grace"),
            "voice": _VOICE_DISPLAY.get(str(a.get("voice")), str(a.get("voice") or "James-SV")),
            "album_title": str(a.get("album_title") or a["category"]),
        }
    return meta


def _sia_album_meta() -> dict[str, dict[str, str]]:
    """category -> {scene, voice, album_title} for Sia-style albums (if present)."""
    try:
        from sia_supplement_themes import SIA_ALBUMS  # type: ignore
    except Exception:
        return {}
    meta: dict[str, dict[str, str]] = {}
    for a in SIA_ALBUMS:
        meta[str(a["category"])] = {
            "scene": str(a.get("scene") or "healing_grace"),
            "voice": _VOICE_DISPLAY.get(str(a.get("voice")), str(a.get("voice") or "Fiona-SV")),
            "album_title": str(a.get("album_title") or a["category"]),
        }
    return meta


def _gothic_album_meta() -> dict[str, dict[str, str]]:
    """category -> {scene, voice, album_title} for gothic worship albums (if present)."""
    try:
        from gothic_worship_themes import GOTHIC_ALBUMS  # type: ignore
    except Exception:
        return {}
    meta: dict[str, dict[str, str]] = {}
    for a in GOTHIC_ALBUMS:
        meta[str(a["category"])] = {
            "scene": str(a.get("scene") or "healing_grace"),
            "voice": _VOICE_DISPLAY.get(str(a.get("voice")), str(a.get("voice") or "Fiona-SV")),
            "album_title": str(a.get("album_title") or a["category"]),
        }
    return meta


def _track_index(name: str) -> int | None:
    m = re.search(r"_(\d{3})\.", name)
    return int(m.group(1)) if m else None


def _song_title(variant: dict, album_title: str) -> str:
    full = str(variant.get("title") or "").strip()
    if " — " in full:
        return full.split(" — ", 1)[1].strip()
    if full:
        return full
    return album_title


def _process_albums(
    album_metas: dict[str, dict[str, str]],
    by_category: dict[str, dict],
    *,
    scene_for,
    voice_for,
    albums_out: list[dict],
    songs_flat: list[dict],
    song_id: int,
) -> int:
    for category, meta in album_metas.items():
        album = by_category.get(category)
        if not album:
            print(f"warn: missing catalog entry for {category}")
            continue
        album_title = meta["album_title"]
        scene = scene_for(category)
        voice = voice_for(category)
        folder = AUDIO_ROOT / category
        audio_files = sorted(
            p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT and not p.name.startswith("._")
        ) if folder.is_dir() else []
        variants = album.get("prompt_variants") or []
        tracks: list[dict] = []

        for audio in audio_files:
            idx = _track_index(audio.name)
            if not idx or idx > len(variants):
                continue
            variant = variants[idx - 1]
            title = _song_title(variant, album_title)
            song_id += 1
            track = {
                "song_id": f"en_v2_{song_id:04d}",
                "index": idx,
                "title": title,
                "full_title": str(variant.get("title") or title),
                "audio_path": str(audio.resolve()),
                "audio_file": audio.name,
                "lyrics": str(variant.get("lyrics") or "").strip(),
                "category": category,
                "album_title": album_title,
                "scene": scene,
                "scene_label": SCENE_LABELS.get(scene, scene),
                "voice": voice,
            }
            tracks.append(track)
            songs_flat.append(track)

        albums_out.append(
            {
                "category": category,
                "album_title": album_title,
                "scene": scene,
                "scene_label": SCENE_LABELS.get(scene, scene),
                "voice": voice,
                "track_count": len(tracks),
                "tracks": tracks,
            }
        )
    return song_id


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    by_category = {str(a.get("category")): a for a in catalog}

    albums_out: list[dict] = []
    songs_flat: list[dict] = []
    song_id = 0

    song_id = _process_albums(
        ALBUM_META,
        by_category,
        scene_for=album_scene,
        voice_for=album_voice,
        albums_out=albums_out,
        songs_flat=songs_flat,
        song_id=song_id,
    )

    # Supplement albums (new distinct songs for thin buckets), if catalog present.
    supp_meta = _supplement_album_meta()
    if supp_meta and SUPP_CATALOG.exists():
        supp_catalog = json.loads(SUPP_CATALOG.read_text(encoding="utf-8"))
        supp_by_cat = {str(a.get("category")): a for a in supp_catalog}
        song_id = _process_albums(
            supp_meta,
            supp_by_cat,
            scene_for=lambda c: supp_meta[c]["scene"],
            voice_for=lambda c: supp_meta[c]["voice"],
            albums_out=albums_out,
            songs_flat=songs_flat,
            song_id=song_id,
        )

    # Sia-style supplement albums (emotive-pop 风格), if catalog present.
    sia_meta = _sia_album_meta()
    if sia_meta and SIA_CATALOG.exists():
        sia_catalog = json.loads(SIA_CATALOG.read_text(encoding="utf-8"))
        sia_by_cat = {str(a.get("category")): a for a in sia_catalog}
        song_id = _process_albums(
            sia_meta,
            sia_by_cat,
            scene_for=lambda c: sia_meta[c]["scene"],
            voice_for=lambda c: sia_meta[c]["voice"],
            albums_out=albums_out,
            songs_flat=songs_flat,
            song_id=song_id,
        )

    # Gothic worship dark-hymn supplement, if catalog present.
    gothic_meta = _gothic_album_meta()
    if gothic_meta and GOTHIC_CATALOG.exists():
        gothic_catalog = json.loads(GOTHIC_CATALOG.read_text(encoding="utf-8"))
        gothic_by_cat = {str(a.get("category")): a for a in gothic_catalog}
        song_id = _process_albums(
            gothic_meta,
            gothic_by_cat,
            scene_for=lambda c: gothic_meta[c]["scene"],
            voice_for=lambda c: gothic_meta[c]["voice"],
            albums_out=albums_out,
            songs_flat=songs_flat,
            song_id=song_id,
        )

    payload = {
        "version": "stateverge_music_en_v2",
        "total_songs": len(songs_flat),
        "audio_root": str(AUDIO_ROOT),
        "catalog_json": str(CATALOG),
        "albums": albums_out,
        "songs_flat": songs_flat,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(songs_flat)} songs → {OUT}")
    by_scene: dict[str, int] = {}
    for s in songs_flat:
        by_scene[s["scene"]] = by_scene.get(s["scene"], 0) + 1
    print("By scene:", by_scene)

    # Keep the authoritative MV title manifest in sync (source of truth for renders).
    try:
        import build_en_title_manifest  # type: ignore
        build_en_title_manifest.main()
    except Exception as exc:  # noqa: BLE001 — manifest is best-effort, never block ingest
        print(f"WARN title manifest rebuild: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
