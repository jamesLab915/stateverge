"""Factory for StateVerge Music Overnight Ambient songs 1-100.

Songs 1-10 are loaded directly from batch 001.
Songs 11-100 are generated with deterministic title/theme/singer/style/lyrics rules.
"""
from __future__ import annotations

from copy import deepcopy
import json
from functools import lru_cache
from pathlib import Path

THEMES = [
    "night_drive",
    "ocean_healing",
    "rainy_window",
    "pre_dawn",
    "open_road",
    "harbor_rest",
    "winter_quiet",
    "city_night",
    "ferry_journey",
    "night_sky_peace",
]

BANNED_PHRASES = (
    "grace will carry you",
    "one more mile",
    "hold on keep moving forward",
)

FIRST_10_TITLES = [
    "Headlights and Hymns",
    "Where the Tide Breathes Slow",
    "Rain Writes on the Window",
    "Gray Before Gold",
    "Open Road, Open Hands",
    "Harbor Keeps the Light On",
    "Snowfall Without Sound",
    "Avenue After Midnight",
    "Deck Side in the Dark",
    "Stars Through the Vent",
]

_THEME_TITLE_BANK = {
    "night_drive": [
        "Milemarker Moonlight",
        "Exit Sign Reverie",
        "Two A.M. Turnpike Psalm",
        "Quiet Lane Benediction",
        "Taillights on the River Road",
        "Interstate Candlelight",
        "Low Beam Lullaby",
        "Between Ramps and Reverence",
        "Dawnline on the Windshield",
    ],
    "ocean_healing": [
        "Saltwind Mercy",
        "Tides for the Heavy Heart",
        "Moonwake Medicine",
        "Shoreline Surrender",
        "Bluewater Breathing",
        "Lanterns by the Jetty",
        "Calm Current, Open Hands",
        "Breaker Hymn at Daybreak",
        "Seaglass and Silence",
    ],
    "rainy_window": [
        "Drizzle on the Fire Escape",
        "Neon in the Raindrops",
        "Windowpane Psalms",
        "Umbrella Bones and Quiet",
        "Soft Thunder Apartment",
        "Streetlamp Through the Mist",
        "Cup of Tea, City Rain",
        "Downpour by the Radiator",
        "Midnight Condensation",
    ],
    "pre_dawn": [
        "Before the Birds Begin",
        "Ember Hour",
        "First Train, Faint Light",
        "Blue Hour Promise",
        "Eastward Mercy",
        "The Hour That Listens",
        "Pale Sky Over Queens",
        "Lamps Before Sunrise",
        "Dawn Finds the Rooftops",
    ],
    "open_road": [
        "Guardrails and Grace Notes",
        "Rest Stop Constellations",
        "Highway Shoulder Prayer",
        "Open Asphalt Alleluia",
        "Long Haul Softly",
        "Compass in the Cupholder",
        "County Lines at Midnight",
        "Northbound Quiet",
        "Last Exit Before Morning",
    ],
    "harbor_rest": [
        "Docklight Lullaby",
        "Mooring Line Prayer",
        "Sleep in the Marina Wind",
        "Pier Lantern Bloom",
        "Anchorage for Tired Souls",
        "Brackish Calm",
        "Keel Against the Moon",
        "Quiet Buoys, Quiet Heart",
        "Harbor Bell at Four",
    ],
    "winter_quiet": [
        "Frost on the Mailbox",
        "Cedar Smoke Midnight",
        "White Street Reverie",
        "Hearthlight on Snow Boots",
        "Windless January",
        "Blanket of Small Stars",
        "Birch Branch Silence",
        "Slow Fire, Slow Breath",
        "Cold Night, Kind Window",
    ],
    "city_night": [
        "Crosswalk at 1:13",
        "Neon Chapel Street",
        "Rooftop Air in August",
        "Last Train Softly",
        "Bodega Light Benediction",
        "Sirens Far Away",
        "Sleepless Block, Gentle Heart",
        "Corner Store Constellation",
        "Taxi Glow Devotion",
    ],
    "ferry_journey": [
        "Wake Lines and Mercy",
        "Terminal at Low Tide",
        "Harbor Crossing Hymn",
        "Deck Rail Prayer",
        "Lanterns on the Upper Bay",
        "Island Lights Ahead",
        "River Span Reverie",
        "Horn in the Fog",
        "Crossing Before Sunrise",
    ],
    "night_sky_peace": [
        "Skylight over the Bedroom Floor",
        "Orion Above the Water Tank",
        "Quiet Constellation Prayer",
        "Moon Through the Curtain Hem",
        "Planet Light on Brick Walls",
        "Saturn Over Avenue C",
        "Asterisms for Insomniacs",
        "Night Orbit, Gentle Heart",
        "Stars over the Laundry Line",
    ],
}

_THEME_STYLE = {
    "night_drive": {
        "genre": "cinematic ambient pop",
        "instrumentation": "muted piano pulses, low analog pads, soft brush percussion",
        "mood": "night highway calm with hopeful resolve",
    },
    "ocean_healing": {
        "genre": "ambient shoreline ballad",
        "instrumentation": "nylon guitar, felt piano, sea-air textures, soft sub bass",
        "mood": "tide-breath restoration and gentle surrender",
    },
    "rainy_window": {
        "genre": "late-night ambient jazz-pop",
        "instrumentation": "warm Rhodes, upright bass whispers, rain-on-glass ambience",
        "mood": "cozy shelter during soft storms",
    },
    "pre_dawn": {
        "genre": "ambient folk-lullaby",
        "instrumentation": "fingerpicked acoustic guitar, airy strings, delicate kick brush",
        "mood": "first-light expectancy and steady comfort",
    },
    "open_road": {
        "genre": "ambient country-pop",
        "instrumentation": "acoustic guitar, pedal steel haze, gentle pulse kick",
        "mood": "wide-road release and unhurried trust",
    },
    "harbor_rest": {
        "genre": "ambient cinematic hymn-pop",
        "instrumentation": "soft piano, bowed cello, distant harbor bell texture",
        "mood": "anchored safety after long travel",
    },
    "winter_quiet": {
        "genre": "neo-classical ambient",
        "instrumentation": "felt piano, sparse string drones, breathy room tone",
        "mood": "snow-muted stillness and deep rest",
    },
    "city_night": {
        "genre": "ambient nocturne synth-pop",
        "instrumentation": "gentle analog arps, warm bass, distant subway rumble",
        "mood": "urban solitude with kind companionship",
    },
    "ferry_journey": {
        "genre": "ambient folk-cinematic",
        "instrumentation": "piano, subtle accordion color, soft orchestral swells",
        "mood": "crossing water with patient courage",
    },
    "night_sky_peace": {
        "genre": "ambient lullaby pop",
        "instrumentation": "celesta sparkles, clouded pads, intimate piano",
        "mood": "small-room peace under a vast sky",
    },
}

_THEME_LYRICS = {
    "night_drive": {
        "place": ["dashboard glow", "turnpike shoulder", "overpass shadow", "rearview halo"],
        "motion": [
            "white lines stitch a patient rhythm",
            "taillights bloom then fade like embers",
            "exit numbers drift like quiet clocks",
            "the engine hums a low, faithful chord",
        ],
        "detail": [
            "guardrails hold the dark in silver",
            "rest stops breathe in sodium light",
            "billboards dim to simple silhouettes",
            "the interstate keeps forgiving speed",
        ],
        "hook": [
            "let the highway sing me back to peace",
            "every mile can soften what I carried",
            "I trade my hurry for a steadier heartbeat",
            "the long road turns my fear into breathing",
        ],
        "outro_image": ["headlights on wet asphalt", "mile signs in fog", "low beams on pines", "dawn under the visor"],
    },
    "ocean_healing": {
        "place": ["moonlit shoreline", "jetty rail", "salted boardwalk", "blackwater cove"],
        "motion": [
            "waves arrive like careful answers",
            "foam unthreads around my ankles",
            "tidal hush keeps time with breathing",
            "the horizon leans closer than before",
        ],
        "detail": [
            "sea wind cools the busy mind",
            "distant buoys mark a patient rhythm",
            "shell fragments glint like tiny lanterns",
            "the current carries what I cannot hold",
        ],
        "hook": [
            "teach my chest the language of slow water",
            "wash the sharp edges down to mercy",
            "let the tide name me gently tonight",
            "every wave returns me to stillness",
        ],
        "outro_image": ["moonwake on dark water", "shore foam at my shoes", "jetty lights in mist", "sea wind through linen"],
    },
    "rainy_window": {
        "place": ["window glass", "fire-escape railing", "radiator hush", "kitchen lamp glow"],
        "motion": [
            "raindrops race then lose their urgency",
            "streetlight halos blur into watercolor",
            "thunder rolls with velvet edges",
            "the kettle answers in a softer key",
        ],
        "detail": [
            "the room becomes a small cathedral of calm",
            "wet tires whisper below the balcony",
            "every pane writes cursive consolation",
            "old worries loosen in the steam",
        ],
        "hook": [
            "let this rainfall tutor me in quiet",
            "every drop is a bell for gentler thoughts",
            "storm outside, sanctuary inside",
            "the glass keeps turning noise into prayer",
        ],
        "outro_image": ["rain trails on glass", "streetlamp in drizzle", "tea steam by the pane", "soft thunder past the block"],
    },
    "pre_dawn": {
        "place": ["blue-hour kitchen", "east-facing rooftop", "subway platform edge", "hallway lamp"],
        "motion": [
            "the sky rehearses pale beginnings",
            "sleeping buildings hold their breath",
            "first trains murmur under concrete",
            "birdsong waits behind the silence",
        ],
        "detail": [
            "coffee warmth steadies both hands",
            "night's weight thins at the window seam",
            "the darkest hour folds without drama",
            "the city slowly unknots its shoulders",
        ],
        "hook": [
            "keep me faithful in this almost-morning",
            "I can hear hope before I see it",
            "gray light carries a quiet promise",
            "daybreak begins inside the chest",
        ],
        "outro_image": ["pale gold on brick", "first birds over rooftops", "platform lights at dawn", "steam from an early cup"],
    },
    "open_road": {
        "place": ["county highway", "rest-stop lot", "windshield horizon", "bridge approach"],
        "motion": [
            "asphalt unrolls like an unworried ribbon",
            "road signs nod in the midnight wind",
            "tires whisper over rain-dark lanes",
            "the map app glows but does not rush me",
        ],
        "detail": [
            "truck lights drift like patient stars",
            "service-plaza coffee tastes like courage",
            "empty exits open generous space",
            "the shoulder grass bows to passing air",
        ],
        "hook": [
            "open road, teach my spirit to unclench",
            "distance can be medicine when taken slowly",
            "every turn invites a softer yes",
            "I travel lighter than I started",
        ],
        "outro_image": ["taillights beyond the bridge", "northbound signs in mist", "rest-stop neon at 3AM", "dawn on the median"],
    },
    "harbor_rest": {
        "place": ["fogged pier", "mooring cleat", "lantern dock", "marina walkway"],
        "motion": [
            "ropes creak with tidal patience",
            "hulls sway like breathing prayer",
            "harbor bells ring far and low",
            "water taps wood in a patient meter",
        ],
        "detail": [
            "salt air settles all my noise",
            "deck lights paint gold on black water",
            "fishermen voices fade into hush",
            "the bay keeps every returning story",
        ],
        "hook": [
            "harbor rest, hold my restless edges",
            "anchor me where kindness does not drift",
            "safe water is still deep water",
            "I arrive softer than I departed",
        ],
        "outro_image": ["dock lantern in fog", "rope rings on timber", "quiet bay at slack tide", "bell echo over water"],
    },
    "winter_quiet": {
        "place": ["frosted window", "snow-lit stoop", "wool blanket", "candlelit table"],
        "motion": [
            "snow settles without asking attention",
            "the radiator clicks a steady pulse",
            "bare branches write shadows on plaster",
            "my breath clouds then slowly clears",
        ],
        "detail": [
            "street noise dissolves under white hush",
            "boots drying by the door smell like cedar",
            "the room glows amber against the cold",
            "winter teaches the courage of stillness",
        ],
        "hook": [
            "let this quiet winter mend me gently",
            "cold air, warm mercy, one steady rhythm",
            "silence is not empty in this season",
            "snowfall blesses what I cannot name",
        ],
        "outro_image": ["snow on iron rails", "cedar smoke above rooftops", "frost lace on glass", "streetlights in flurries"],
    },
    "city_night": {
        "place": ["crosswalk glow", "bodega awning", "subway stairwell", "rooftop ledge"],
        "motion": [
            "neon puddles ripple under sneakers",
            "late buses sigh at empty curbs",
            "elevated tracks hum a distant chord",
            "window grids blink into softer patterns",
        ],
        "detail": [
            "sirens pass and leave a tender silence",
            "corner stores keep one light awake",
            "taxi beams brush the building walls",
            "the avenue learns a slower heartbeat",
        ],
        "hook": [
            "city night, braid peace through all this motion",
            "let crowded streets become a gentle psalm",
            "I am small here, never abandoned",
            "urban midnight can still cradle rest",
        ],
        "outro_image": ["neon on wet concrete", "last train lights", "rooftop breeze at 2AM", "taxi glow on brick"],
    },
    "ferry_journey": {
        "place": ["deck rail", "terminal gate", "upper bay crossing", "ferry cabin window"],
        "motion": [
            "wake lines open behind the stern",
            "horn notes fold into river fog",
            "the vessel leans then rights itself",
            "island lights pull closer with each minute",
        ],
        "detail": [
            "passengers share a wordless patience",
            "cold wind tastes like distance and home",
            "dock workers wave under sodium lamps",
            "water and sky trade shades of slate",
        ],
        "hook": [
            "carry me steady across this dark water",
            "every crossing rewrites what fear predicted",
            "between two shores, I find a middle peace",
            "safe arrival starts long before the dock",
        ],
        "outro_image": ["wake glow under moon", "terminal lights in mist", "horn echo at the narrows", "rope thrown to the pier"],
    },
    "night_sky_peace": {
        "place": ["bedroom skylight", "apartment fire escape", "rooftop water tank", "curtain gap"],
        "motion": [
            "constellations drift above brick chimneys",
            "the moon paints silver on the floorboards",
            "ceiling fan circles in a quiet orbit",
            "planet light reaches through city haze",
        ],
        "detail": [
            "tiny rooms still open to forever",
            "neighbors sleep and the walls exhale",
            "the universe leans close to ordinary things",
            "starlight turns insomnia into listening",
        ],
        "hook": [
            "night sky peace, widen this small room",
            "teach my thoughts to travel at star speed",
            "above my ceiling, quiet keeps expanding",
            "I rest beneath a patient cosmos",
        ],
        "outro_image": ["orion over rooftops", "moon stripe on the wall", "stars through curtain hem", "planet glow above water tanks"],
    },
}

_VOICE_TOUCH = {
    "James-SV": "my baritone leans warm and low",
    "Fiona-SV": "my alto settles light as linen",
}

_COMFORT_LINES = [
    "I loosen my shoulders one breath at a time",
    "I let the hour hold what I cannot fix",
    "My pulse slows down to the room's quiet tempo",
    "I leave tomorrow folded at the doorway",
    "The pressure in my chest untangles softly",
    "I name my grief and it turns less sharp",
    "I listen long enough to hear mercy moving",
    "I trade control for a steadier trust",
]

_FAITH_LINES = [
    "A small prayer rises without any performance",
    "I remember love can be gentle and strong",
    "The Holy feels near in ordinary light",
    "I am guided without needing spectacle",
    "Compassion meets me where words run out",
    "I am accompanied in the quiet middle",
    "Tenderness arrives before explanation",
    "I am known here, even in fragments",
]

_RELEASE_LINES = [
    "I set down the conversations I kept replaying",
    "I uncurl the fear I carried from daylight",
    "I forgive my unfinished list for tonight",
    "I stop negotiating with what I cannot change",
    "I loosen the knot between memory and worry",
    "I let the unspoken ache breathe on its own",
    "I stop performing strength for an empty room",
    "I make room for peace to arrive unforced",
]

_PROMISE_LINES = [
    "Peace grows best when I stop rushing it",
    "Hope can be quiet and still be true",
    "Healing keeps a slower, kinder clock",
    "Even now, tomorrow is learning my name",
    "I can rest before everything is solved",
    "Mercy does not require perfect timing",
    "This night is not a trap, just a passage",
    "I am held through the parts I cannot map",
]

_CLOSING_LINES = [
    "I keep breathing until the edges soften.",
    "I stay present while the dark grows mild.",
    "I choose gentleness over urgency tonight.",
    "I let the silence finish what it started.",
    "I trust the slow work happening unseen.",
    "I rest inside this unhurried hour.",
    "I welcome calm like an old friend home.",
    "I wait for dawn without chasing it.",
]

_CHORUS_FAITH = [
    "You meet me in whispers, not thunder.",
    "Kindness keeps watch while the world sleeps.",
    "Your mercy is close, never loud.",
    "Love stays awake with me here.",
    "A quiet blessing lands on this hour.",
    "I am not alone in the longest night.",
    "Steady grace threads through every breath.",
    "Peace has a pulse and I can feel it.",
]

_CHORUS_CLOSE = [
    "By morning, this heart will open wider.",
    "By daybreak, I will be lighter than before.",
    "Till sunrise, keep this calm around me.",
    "When dawn arrives, let me carry this peace.",
    "Through first light, hold me in this rhythm.",
    "Until the sky turns gold, stay near.",
    "Let the night end softly, not suddenly.",
    "Lead me to morning one quiet step.",
]

_OUTRO_TAIL = [
    "the room finally exhales with me",
    "my heartbeat finds a steadier lane",
    "the long night turns compassionate",
    "I close my eyes without resistance",
    "the coming dawn feels kind already",
    "I drift into rest without pretending",
    "everything harsh in me softens",
    "I sleep inside a gentle promise",
]

_STYLE_KEYS = ["C major", "D major", "E minor", "F major", "G major", "A minor", "B minor"]

_REPO = Path(__file__).resolve().parents[2]
_BATCH_001_PATH = _REPO / "data" / "music_library" / "overnight_ambient" / "batches" / "overnight_batch_001.json"


def theme_for_song_id(song_id: int) -> str:
    if song_id < 1 or song_id > 100:
        raise ValueError("song_id must be in range 1..100")
    return THEMES[(((song_id - 1) // 10) * 3 + ((song_id - 1) % 10)) % 10]


def singer_for_song_id(song_id: int) -> str:
    if song_id < 1 or song_id > 100:
        raise ValueError("song_id must be in range 1..100")
    return "James-SV" if (song_id % 2 == 1) else "Fiona-SV"


def position_for_song_id(song_id: int) -> str:
    if song_id < 1 or song_id > 100:
        raise ValueError("song_id must be in range 1..100")
    return "A" if (((song_id - 1) // 10) % 2 == 0) else "B"


def _build_song_titles() -> list[str]:
    titles = list(FIRST_10_TITLES)
    used_per_theme = {theme: 0 for theme in THEMES}
    for song_id in range(11, 101):
        theme = theme_for_song_id(song_id)
        idx = used_per_theme[theme]
        theme_titles = _THEME_TITLE_BANK[theme]
        if idx >= len(theme_titles):
            raise ValueError(f"not enough titles for theme={theme}")
        titles.append(theme_titles[idx])
        used_per_theme[theme] += 1
    if len(titles) != 100:
        raise ValueError("SONG_TITLES must contain exactly 100 items")
    if len(set(titles)) != 100:
        raise ValueError("SONG_TITLES must be unique")
    if titles[:10] != FIRST_10_TITLES:
        raise ValueError("first 10 titles must match batch 001 exactly")
    return titles


SONG_TITLES: list[str] = _build_song_titles()
_TITLE_BY_ID = {idx + 1: title for idx, title in enumerate(SONG_TITLES)}


def _pick(values: list[str], song_id: int, salt: int) -> str:
    return values[(song_id * 11 + salt * 7) % len(values)]


def _line_from_template(templates: list[str], song_id: int, **kwargs: str) -> str:
    return templates[song_id % len(templates)].format(**kwargs)


def build_style(song_id: int, theme: str, singer: str) -> str:
    if song_id < 1 or song_id > 100:
        raise ValueError("song_id must be in range 1..100")
    if theme not in _THEME_STYLE:
        raise ValueError(f"unknown theme: {theme}")
    if singer not in _VOICE_TOUCH:
        raise ValueError(f"unknown singer: {singer}")

    profile = _THEME_STYLE[theme]
    bpm = 60 + ((song_id * 7 + 3) % 16)  # 60..75
    key = _STYLE_KEYS[(song_id + len(theme)) % len(_STYLE_KEYS)]
    voice = "warm reassuring baritone" if singer == "James-SV" else "gentle intimate alto"
    return (
        f"Overnight ambient original, {voice}, {profile['genre']}, "
        f"{profile['instrumentation']}, {bpm} BPM, {key}, {profile['mood']}, "
        "faith-touched not preachy, English lyrics, long-listening sleep-safe dynamics"
    )


def _build_generated_lyrics(song_id: int, title: str, theme: str, singer: str) -> dict[str, object]:
    bank = _THEME_LYRICS[theme]

    v1_templates = [
        "{title} settles over the {place}.",
        "Under {title}, the {place} turns still.",
        "{title} moves softly through the {place}.",
        "Tonight, {title} hangs above the {place}.",
    ]
    v2_templates = [
        "Inside {title}, I let this night re-teach me rest.",
        "With {title}, I stop rehearsing what I cannot rewrite.",
        "During {title}, my breathing finally chooses patience.",
        "In {title}, I set down the need to force the morning.",
    ]
    chorus_templates = [
        "{title}, keep me in your quiet rhythm tonight.",
        "{title}, sing low until my pulse grows gentle.",
        "{title}, stay close while the dark becomes kind.",
        "{title}, hold this hour with a steady hand.",
    ]
    outro_templates = [
        "{title} - {image}; {tail}.",
        "{title} - {tail}, with {image}.",
        "{title} - {image}, and {tail}.",
        "{title} - {tail}; {image}.",
    ]

    verse1 = [
        _line_from_template(v1_templates, song_id, title=title, place=_pick(bank["place"], song_id, 1)),
        f"{_pick(bank['motion'], song_id, 2)} while {_pick(bank['detail'], song_id, 3)}.",
        f"{_pick(_COMFORT_LINES, song_id, 4)}, and {_VOICE_TOUCH[singer]}.",
        f"{_pick(_FAITH_LINES, song_id, 5)} beneath {_pick(bank['place'], song_id, 6)}.",
    ]
    chorus = [
        _line_from_template(chorus_templates, song_id, title=title),
        _pick(bank["hook"], song_id, 7).capitalize() + ".",
        _pick(_CHORUS_FAITH, song_id, 8),
        _pick(_CHORUS_CLOSE, song_id, 9),
    ]
    verse2 = [
        _line_from_template(v2_templates, song_id, title=title),
        f"{_pick(_RELEASE_LINES, song_id, 10)} as {_pick(bank['motion'], song_id, 11)}.",
        f"{_pick(_PROMISE_LINES, song_id, 12)} while {_pick(bank['detail'], song_id, 13)}.",
        _pick(_CLOSING_LINES, song_id, 14),
    ]
    outro = _line_from_template(
        outro_templates,
        song_id,
        title=title,
        image=_pick(bank["outro_image"], song_id, 15),
        tail=_pick(_OUTRO_TAIL, song_id, 16),
    )

    return {
        "verse1": verse1,
        "chorus": chorus,
        "verse2": verse2,
        "outro": outro,
    }


@lru_cache(maxsize=1)
def _existing_batch_001() -> dict[int, dict[str, object]]:
    raw = json.loads(_BATCH_001_PATH.read_text(encoding="utf-8"))
    songs = raw.get("songs")
    if not isinstance(songs, list):
        raise ValueError("overnight_batch_001.json missing songs array")
    by_id: dict[int, dict[str, object]] = {}
    for song in songs:
        sid = int(song.get("song_id") or 0)
        by_id[sid] = song
    for sid in range(1, 11):
        if sid not in by_id:
            raise ValueError(f"batch 001 missing song_id={sid}")
    return by_id


def song_for_id(song_id: int) -> dict[str, object]:
    if song_id < 1 or song_id > 100:
        raise ValueError("song_id must be in range 1..100")
    if song_id <= 10:
        return deepcopy(_existing_batch_001()[song_id])

    title = _TITLE_BY_ID[song_id]
    theme = theme_for_song_id(song_id)
    singer = singer_for_song_id(song_id)
    position = position_for_song_id(song_id)
    style = build_style(song_id, theme, singer)
    lyrics = _build_generated_lyrics(song_id, title, theme, singer)
    return {
        "song_id": song_id,
        "title": title,
        "position": position,
        "singer": singer,
        "theme": theme,
        "style": style,
        "lyrics": lyrics,
    }


def _validate_generated_songs() -> None:
    songs = [song_for_id(sid) for sid in range(11, 101)]

    if len({s["title"] for s in songs}) != 90:
        raise ValueError("generated titles are not unique for songs 11-100")

    chorus_seen: set[str] = set()
    verse1_seen: set[str] = set()
    verse2_seen: set[str] = set()
    outro_seen: set[str] = set()

    for song in songs:
        sid = int(song["song_id"])
        lyrics = song["lyrics"]
        if not isinstance(lyrics, dict):
            raise ValueError(f"song {sid}: lyrics must be a dict")
        verse1 = lyrics.get("verse1")
        chorus = lyrics.get("chorus")
        verse2 = lyrics.get("verse2")
        outro = lyrics.get("outro")
        if not (isinstance(verse1, list) and len(verse1) == 4):
            raise ValueError(f"song {sid}: verse1 must have 4 lines")
        if not (isinstance(chorus, list) and len(chorus) == 4):
            raise ValueError(f"song {sid}: chorus must have 4 lines")
        if not (isinstance(verse2, list) and len(verse2) == 4):
            raise ValueError(f"song {sid}: verse2 must have 4 lines")
        if not (isinstance(outro, str) and outro.strip()):
            raise ValueError(f"song {sid}: outro must be non-empty string")

        chorus_blob = "\n".join(chorus).strip().lower()
        verse1_blob = "\n".join(verse1).strip().lower()
        verse2_blob = "\n".join(verse2).strip().lower()
        outro_blob = outro.strip().lower()
        if chorus_blob in chorus_seen:
            raise ValueError(f"song {sid}: duplicate chorus")
        if verse1_blob in verse1_seen:
            raise ValueError(f"song {sid}: duplicate verse1")
        if verse2_blob in verse2_seen:
            raise ValueError(f"song {sid}: duplicate verse2")
        if outro_blob in outro_seen:
            raise ValueError(f"song {sid}: duplicate outro")
        chorus_seen.add(chorus_blob)
        verse1_seen.add(verse1_blob)
        verse2_seen.add(verse2_blob)
        outro_seen.add(outro_blob)

        text_blob = json.dumps(lyrics, ensure_ascii=False).lower()
        for phrase in BANNED_PHRASES:
            if phrase in text_blob:
                raise ValueError(f"song {sid}: contains banned phrase '{phrase}'")

        if song["theme"] != theme_for_song_id(sid):
            raise ValueError(f"song {sid}: theme schedule mismatch")
        if song["singer"] != singer_for_song_id(sid):
            raise ValueError(f"song {sid}: singer rotation mismatch")
        if song["position"] != position_for_song_id(sid):
            raise ValueError(f"song {sid}: position schedule mismatch")


_validate_generated_songs()

