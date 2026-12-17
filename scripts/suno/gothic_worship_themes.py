#!/usr/bin/env python3
"""Gothic worship EN supplement — 8 dark-hymn titles for vocal_v2 library.

Consumed by:
  - build_gothic_worship_catalog.py  -> Suno generation catalog + taxonomy
  - music_en/build_albums_en.py      -> albums_en.json ingest
"""
from __future__ import annotations

GOTHIC_SLOT_OFFSET = 7000

GOTHIC_ALBUMS: list[dict[str, str]] = [
    {
        "category": "gothic_worship_unraveling",
        "emotion": "healing",
        "voice": "fiona_sv",
        "scene": "healing_grace",
        "album_title": "Hymns for the Unraveling",
        "scene_label": "Grace Carries You",
    },
]

# (title, emotion, style_prompt, lyric_seed_lines)
SONGS: list[tuple[str, str, str, list[str]]] = [
    (
        "Hollow Surrender (Hymn for the Unraveling)",
        "strength",
        "haunting alto voice, vulnerable and cracked, gothic worship, industrial percussion, orchestral swell, war drums, harp glissando, gospel choir stabs, spiritual wrestling, doubt before surrender, valley of shadow, wilderness testing, broken but rebuilding, slow 60 BPM verses exploding into a 130 BPM chorus",
        [
            "I walked the valley with an empty name",
            "Every prayer came back like wind and ash",
            "Still I kneel where the shadow breaks",
            "Hollow surrender, rebuild me again",
        ],
    ),
    (
        "Harbor Silence",
        "anxiety",
        "breathy whisper verses building to a soaring chorus, downtempo electronic pulse under acoustic instrumentation, organ swell, choir pads, field-recorded rain, anger at silence resolving into acceptance, silence of God, waiting in the dark, unanswered prayer, steady 90 BPM pulse throughout, dynamics carry the tension",
        [
            "I waited in the harbor with no reply",
            "Rain on the railing, unanswered night",
            "Anger softens into quiet trust",
            "Harbor silence, still I stay",
        ],
    ),
    (
        "Cinder of Returns (Psalm of the Broken)",
        "hope",
        "ethereal female vocals with vibrato, cathedral reverb, modern hymn reimagined as arena anthem, deep sub bass, detuned music box, solo violin, fear held gently until it becomes courage, a vigil kept through the longest night, slow 60 BPM verses exploding into a 130 BPM chorus",
        [
            "Fear sat gentle in the longest night",
            "A music box hummed under cathedral light",
            "Cinder of returns, courage from the ash",
            "Psalm of the broken, rising at last",
        ],
    ),
    (
        "Shroud of Unravels",
        "healing",
        "raspy female vocals, emotionally raw, powerful belting, gothic worship, industrial percussion, orchestral swell, solo violin, distant thunder, anger at silence resolving into acceptance, a vigil kept through the longest night, steady 90 BPM pulse throughout, dynamics carry the tension",
        [
            "Thunder far off and a vigil kept",
            "I tore the shroud of every unanswered breath",
            "Anger unraveling into grace",
            "Hold me through the longest night",
        ],
    ),
    (
        "Harbor of Kneels",
        "healing",
        "raspy female vocals, emotionally raw, powerful belting, gothic worship, industrial percussion, orchestral swell, harp glissando, synth drone, church bells, anger at silence resolving into acceptance, prodigal return, storm and shelter, refiner's fire, steady 90 BPM pulse throughout, dynamics carry the tension",
        [
            "Storm at my back and shelter ahead",
            "Prodigal feet on the harbor stones",
            "Refiner's fire, I kneel and stay",
            "Harbor of kneels, take me home",
        ],
    ),
    (
        "Ashes of Unbroken",
        "strength",
        "breathy whisper verses building to a soaring chorus, downtempo electronic pulse under acoustic instrumentation, field-recorded rain, choir pads, anger at silence resolving into acceptance, valley of shadow, wilderness testing, broken but rebuilding, tempo building from 70 to 140 BPM",
        [
            "Broken but rebuilding in the rain",
            "Wilderness testing every fragile frame",
            "Ashes of unbroken, I rise again",
            "From seventy to a hundred forty, I remain",
        ],
    ),
    (
        "Hymn and Endures (A Prayer in the Dark)",
        "hope",
        "ethereal female vocals with vibrato, cathedral reverb, trip-hop influenced, atmospheric, slow-burn crescendo, war drums, gospel choir stabs, distant thunder, anger at silence resolving into acceptance, valley of shadow, wilderness testing, broken but rebuilding, steady 90 BPM pulse throughout, dynamics carry the tension",
        [
            "A prayer in the dark that still endures",
            "War drums under a quiet hymn",
            "Valley of shadow, I walk and wait",
            "Broken rebuilding, hope remains",
        ],
    ),
    (
        "Ember and Burns Clean",
        "healing",
        "childlike vocal fragility over a devastating final note, trip-hop influenced, atmospheric, slow-burn crescendo, harp glissando, piano, exhaustion and surrender to something larger, the space between falling and being caught, steady 90 BPM pulse throughout, dynamics carry the tension",
        [
            "Exhausted ember, burning clean",
            "The space between falling and being caught",
            "Surrender to something larger than me",
            "Fragile note, held until the end",
        ],
    ),
]
