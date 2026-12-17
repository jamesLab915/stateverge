"""MUSIC DNA extraction from verified public domain candidates."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from public_domain_music.config import DNA_DIR

# Curated DNA profiles — V1 uses expert-encoded DNA, not ML extraction from recordings.
_DNA_PROFILES: dict[str, dict[str, Any]] = {
    "pd_zh_molihua": {
        "melody_contour": "stepwise pentatonic ascent, gentle arch phrase",
        "scale": "pentatonic (D major pentatonic common)",
        "mode": "major pentatonic",
        "tonal_center": "D / F",
        "tempo_estimate": 76,
        "meter": "4/4",
        "phrase_length": "4+4 bars",
        "hook_phrase": "好一朵美丽的茉莉花",
        "motif": "repeated descending fifth",
        "emotional_character": "gentle, pure, romantic folk",
        "original_structure": "verse-chorus folk",
        "lyric_theme": "praise of jasmine flower, subtle love",
        "lyric_density": "medium",
        "rhyme_pattern": "AABB folk",
        "cultural_elements": ["Jiangnan folk", "folk song"],
        "adaptation_freedom": "high",
        "tipsy_compatibility": 0.88,
        "recommended_style": "TIPSY_A",
        "risk_notes": "Do not copy Zhou Xuan or modern pop arrangements",
    },
    "pd_zh_caiyunzhuiyue": {
        "melody_contour": "flowing cantonese pentatonic, wave-like phrases",
        "scale": "pentatonic with jazz color",
        "mode": "major with modal borrowings",
        "tonal_center": "G",
        "tempo_estimate": 80,
        "meter": "4/4",
        "phrase_length": "8-bar phrases",
        "hook_phrase": "彩云追月",
        "motif": "syncopated rising fourth",
        "emotional_character": "elegant, moonlit, Lingnan",
        "original_structure": "A-A-B instrumental",
        "lyric_theme": "moon, clouds, night harbour",
        "lyric_density": "low (instrumental first)",
        "cultural_elements": ["Guangdong", "Cantonese light music", "guzheng"],
        "adaptation_freedom": "high",
        "tipsy_compatibility": 0.91,
        "recommended_style": "TIPSY_B",
        "risk_notes": "No copy of famous CCTV/orchestral versions",
    },
    "pd_zh_erquan": {
        "melody_contour": "melismatic erhu lament, wide expressive arcs",
        "scale": "D minor pentatonic with chromatic passing",
        "mode": "minor / dorian color",
        "tonal_center": "D",
        "tempo_estimate": 60,
        "meter": "free rubato → 4/4 adaptation",
        "phrase_length": "long breath phrases",
        "hook_phrase": "opening descending minor motif",
        "motif": "minor second sigh figure",
        "emotional_character": "contemplative, bittersweet, night",
        "original_structure": "through-composed instrumental",
        "lyric_theme": "none (instrumental)",
        "lyric_density": "none",
        "cultural_elements": ["Wuxi erhu", "Jiangnan"],
        "adaptation_freedom": "medium",
        "tipsy_compatibility": 0.86,
        "recommended_style": "TIPSY_C",
        "risk_notes": "Preserve emotional DNA not exact performance copy",
    },
}


def extract_music_dna(candidate: dict[str, Any], *, preservation_level: str) -> dict[str, Any]:
    track_id = candidate["track_id"]
    profile = _DNA_PROFILES.get(track_id, {})
    dna = {
        "track_id": track_id,
        "source_title": candidate.get("original_title", ""),
        "language": candidate.get("language", ""),
        "dialect": candidate.get("dialect", ""),
        "preservation_level": preservation_level,
        **profile,
    }
    if not profile:
        dna.update(
            {
                "melody_contour": "unknown — conservative adaptation",
                "adaptation_freedom": "low",
                "tipsy_compatibility": 0.5,
                "recommended_style": "TIPSY_A",
                "risk_notes": "Insufficient DNA — use inspired-by only",
            }
        )
    return dna


def save_music_dna(dna: dict[str, Any]) -> Path:
    DNA_DIR.mkdir(parents=True, exist_ok=True)
    path = DNA_DIR / f"{dna['track_id']}_dna.json"
    path.write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
