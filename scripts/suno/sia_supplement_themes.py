#!/usr/bin/env python3
"""Sia-style EN supplement themes — 4 emotive-pop "风格" albums, 10 distinct songs each.

These are Sia-INSPIRED (mood reference only, original StateVerge sound — see the
sia_* style_influences in stateverge_radio_brand.json). Lyrics stay hymn/faith-rooted
per the brand creative_foundation; the Sia character lives in the vocal delivery and
production, not in any artist imitation. Each album maps to one (thin) emotion bucket
so the new songs also strengthen strength/hope/healing/anxiety.

Slot offset 6000 keeps lyric differentiation from colliding with v1 (0-499),
v2 (1000-1300) or wave-1 supplement (5000-5099).

Consumed by:
  - build_sia_supplement_catalog.py  -> Suno generation catalog + taxonomy registration
  - music_en/build_albums_en.py      -> albums_en.json ingest (sia albums)
"""
from __future__ import annotations

# Slot offset (after wave-1 supplement at 5000-5099).
SIA_SLOT_OFFSET = 6000

# One album per Sia "风格"; THEMES is keyed by CATEGORY (not emotion) so albums may
# share an emotion bucket without colliding. influence must be a sia_* key in
# stateverge_radio_brand.json style_influences; scene must be a scene_variants key.
SIA_ALBUMS: list[dict[str, str]] = [
    {
        "category": "sia_strength",
        "emotion": "strength",
        "voice": "fiona_sv",
        "scene": "light_ahead",
        "influence": "sia_anthem",
        "album_title": "Unshakable",
        "scene_label": "Open Road",
    },
    {
        "category": "sia_hope",
        "emotion": "hope",
        "voice": "fiona_sv",
        "scene": "light_ahead",
        "influence": "sia_breakthrough",
        "album_title": "Rise Again",
        "scene_label": "Light Ahead",
    },
    {
        "category": "sia_healing",
        "emotion": "healing",
        "voice": "fiona_sv",
        "scene": "healing_grace",
        "influence": "sia_stripped",
        "album_title": "Tender Mercy",
        "scene_label": "Grace Carries You",
    },
    {
        "category": "sia_anxiety",
        "emotion": "anxiety",
        "voice": "fiona_sv",
        "scene": "still_waters",
        "influence": "sia_electro_calm",
        "album_title": "Still My Fear",
        "scene_label": "Still Waters",
    },
]

THEMES: dict[str, list[tuple[str, list[str]]]] = {
    "sia_strength": [
        ("Stronger Than the Storm", [
            "I have stood where the thunder breaks",
            "Felt the ground give way beneath",
            "But the One who holds the sky",
            "Holds me stronger than the storm",
        ]),
        ("I Will Not Break", [
            "Bend me, the wind, I will not fall",
            "Press me low and I rise again",
            "Every crack lets the light come through",
            "I will bow but I will not break",
        ]),
        ("Ground Beneath My Feet", [
            "When the floor is shifting sand",
            "And the future has no name",
            "There's a rock that does not move",
            "Solid ground beneath my feet",
        ]),
        ("Louder Than the Fear", [
            "All the voices in my head",
            "Telling me to give it up",
            "But a greater voice has spoken",
            "Louder than the loudest fear",
        ]),
        ("Rise Like the Morning", [
            "Knocked down to the lowest place",
            "Ash and ember, spent and gray",
            "Still a fire learns to climb",
            "I will rise like the morning",
        ]),
        ("Steel and Mercy", [
            "Make me tender, make me strong",
            "Soft enough to feel the wrong",
            "Hard enough to hold the line",
            "Steel and mercy intertwined",
        ]),
        ("Hold the Line of Hope", [
            "When retreat is all I want",
            "And surrender sings so sweet",
            "Give me grit to plant my feet",
            "And hold the line of hope",
        ]),
        ("Carried by a Greater Strength", [
            "I ran until my strength was gone",
            "Knees that buckled on the road",
            "Then I felt the weight lift off",
            "Carried by a greater strength",
        ]),
        ("Fire That Won't Go Out", [
            "They have tried to douse the flame",
            "Tried to drown it in the rain",
            "But it burns against the doubt",
            "It's a fire that won't go out",
        ]),
        ("Standing After the Fall", [
            "Count the times that I went down",
            "Count the dust upon my hands",
            "Still I'm here against it all",
            "Standing after every fall",
        ]),
    ],
    "sia_hope": [
        ("Set My Spirit Free", [
            "Years of holding what I feared",
            "Chains I forged and then revered",
            "Now the lock is giving way",
            "He has set my spirit free",
        ]),
        ("The Sky Is Opening", [
            "Heavy clouds that would not part",
            "Shut the light out from my heart",
            "Now a seam of gold appears",
            "And the sky is opening",
        ]),
        ("Run Toward the Light", [
            "Done with hiding in the gray",
            "Done with shrinking from the day",
            "I will sprint with all my might",
            "I will run toward the light",
        ]),
        ("Every Chain Is Falling", [
            "Link by link the iron groans",
            "What enslaved me loosens, moans",
            "I can hear the shackles calling",
            "Every chain is falling",
        ]),
        ("Hope Is Breaking Through", [
            "Cracks across the hardened ground",
            "Where I thought no green was found",
            "Something living pushes up",
            "Hope is breaking through",
        ]),
        ("Lift Me Past the Dark", [
            "I have crawled the lowest mile",
            "Made the midnight my address",
            "Lift me higher than the dark",
            "Into morning's tenderness",
        ]),
        ("Wings I Didn't Know", [
            "Standing trembling at the edge",
            "Sure the fall would be the end",
            "Then I felt the lifting air",
            "Wings I didn't know were there",
        ]),
        ("Dawn Will Always Come", [
            "However long the night has run",
            "However hidden grown the sun",
            "This is what the dark forgot",
            "Dawn will always come",
        ]),
        ("Higher Than the Pain", [
            "Let it ache and let it burn",
            "I have one more thing to learn",
            "There's a place above the rain",
            "Rising higher than the pain",
        ]),
        ("Made Alive Again", [
            "I was numb and I was through",
            "Nothing left to carry through",
            "Then a breath moved in my chest",
            "I was made alive again",
        ]),
    ],
    "sia_healing": [
        ("Let the Tears Come", [
            "You don't have to hold it in",
            "All the grief beneath the skin",
            "Let it soften, let it run",
            "Let the gentle tears come",
        ]),
        ("Mend What's Broken", [
            "Bring the pieces in your hands",
            "More than anyone understands",
            "Lay them down and let them be",
            "Mended tenderly",
        ]),
        ("Gently He Restores", [
            "Not with thunder, not with blame",
            "Not with shouting out my name",
            "But a quiet at the core",
            "Gently He restores",
        ]),
        ("Scars Become a Song", [
            "What once cut so deep and wide",
            "What I worked so hard to hide",
            "Now I carry it along",
            "Scars become a song",
        ]),
        ("Pour the Healing Over Me", [
            "Like a balm upon the burn",
            "Like the rest the weary earn",
            "Let it cover, let it free",
            "Pour the healing over me",
        ]),
        ("Soft Place to Fall", [
            "Tired of being strong alone",
            "Tired of holding up the stone",
            "Here at last I have it all",
            "A soft place to fall",
        ]),
        ("Wholeness After Winter", [
            "Frozen ground and barren tree",
            "All the death that winter brings",
            "Still beneath the cold I see",
            "Wholeness after winter",
        ]),
        ("Quiet the Wound", [
            "It has throbbed so long, this ache",
            "Robbed the rest I cannot take",
            "Lay Your hand and let it soon",
            "Quiet the wound",
        ]),
        ("Held Through the Breaking", [
            "When the breaking had to come",
            "When there was no holding on",
            "Even there I was not shaking",
            "Held through the breaking",
        ]),
        ("Grace Over the Ruins", [
            "Walk me through the broken stone",
            "All the dreams I'd called my own",
            "Something blooms among the ruins",
            "Grace over the ruins",
        ]),
    ],
    "sia_anxiety": [
        ("When the Panic Rises", [
            "Heart that hammers in the dark",
            "Breath that snags and will not start",
            "Speak the word that always quiets",
            "When the panic rises",
        ]),
        ("Breathe Through the Night", [
            "In for four and out for eight",
            "Let the trembling dissipate",
            "You will make it to the light",
            "Breathe through the night",
        ]),
        ("Quiet the Racing Heart", [
            "Thoughts that lap me round and round",
            "Spinning faster, gaining ground",
            "Lay a stillness at the start",
            "Quiet the racing heart",
        ]),
        ("Peace Louder Than Fear", [
            "Let the dread declare its worst",
            "Let it threaten, let it curse",
            "Still a calmer voice is here",
            "Peace louder than fear",
        ]),
        ("Anchor in the Anxious Hour", [
            "When the worry pulls the tide",
            "And there's nowhere left to hide",
            "Drop me down beneath the power",
            "Anchor in the anxious hour",
        ]),
        ("You Hold the Trembling", [
            "Hands that shake and will not still",
            "Knees that buckle 'gainst my will",
            "Even this You're handling",
            "You hold the trembling",
        ]),
        ("Calm Comes Like a Tide", [
            "Slow and sure across the sand",
            "Covering the restless land",
            "Rising gentle, reaching wide",
            "Calm comes like a tide",
        ]),
        ("Fear Has No Address Here", [
            "Build the house of quiet trust",
            "Let the worry turn to dust",
            "Post the watch and make it clear",
            "Fear has no address here",
        ]),
        ("Steady When I Shake", [
            "All my certainties dissolve",
            "All my brave words come apart",
            "You are steady when I shake",
            "Holding up my caving heart",
        ]),
        ("The Worry Loosens Its Grip", [
            "Knuckles white around the dread",
            "Tighter than the words I've said",
            "Finger by finger let it slip",
            "The worry loosens its grip",
        ]),
    ],
}


def all_titles() -> list[str]:
    out: list[str] = []
    for songs in THEMES.values():
        out.extend(t for t, _ in songs)
    return out


if __name__ == "__main__":
    for cat, songs in THEMES.items():
        print(f"{cat}: {len(songs)} songs")
    titles = all_titles()
    print(f"total: {len(titles)} | unique: {len(set(titles))}")
