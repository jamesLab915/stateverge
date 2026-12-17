"""Suno generation packets + YouTube metadata for holiday variants."""
from __future__ import annotations

from typing import Any

from agents.holiday_albums.spec import HolidayConfig, SongPlan, Variant, slugify

# Differentiation seeds keep N tracks distinct while sharing one sonic identity.
# Generic fallback is used for any holiday not listed here.
_SEED_BANKS: dict[str, list[str]] = {
    "christmas": [
        "first snowfall over the harbor",
        "candle in a quiet window",
        "the last ferry home on Christmas Eve",
        "lights on a sleeping city",
        "an empty church at midnight",
        "snow on the fire escape",
        "the warmth of an old kitchen",
        "a letter that never got sent",
        "footprints in fresh snow",
        "a phone call across the miles",
        "the morning after the storm",
        "strangers sharing a train platform",
        "frost on the river at dawn",
        "a child asleep by the tree",
        "carols drifting down the avenue",
        "the hush before sunrise",
        "a single star over Manhattan",
        "the long walk home in the cold",
        "memories of a snowy childhood",
        "peace in a busy season",
        "a fire that never goes out",
        "the quiet between the bells",
        "grace for the lonely night",
        "coming home after years away",
    ],
    "easter": [
        "first light after the long night",
        "blossoms breaking through cold ground",
        "the empty tomb at dawn",
        "rivers running again in spring",
        "an old garden coming back to life",
        "morning mist over green fields",
        "a heavy stone rolled away",
        "the first warm wind of the year",
        "new leaves on a bare branch",
        "hope after the hardest winter",
        "birdsong returning to the trees",
        "rain that makes everything grow",
        "a quiet sunrise over the water",
        "walking out into the open air",
        "the weight finally lifting",
        "children running through wildflowers",
        "light through the cathedral glass",
        "a promise that was kept",
        "the road home in the spring",
        "joy too big to hold inside",
        "forgiveness like fresh rain",
        "the dawn that changed everything",
        "still waters in the morning",
        "everything made new",
    ],
    "halloween": [
        "midnight on an empty street",
        "fog rolling off the harbor",
        "the house at the end of the block",
        "shadows under the full moon",
        "something moving in the dark",
        "the last train after midnight",
        "candlelight in a cracked window",
        "footsteps with no one there",
        "a cold wind through bare trees",
        "the clock striking thirteen",
        "lanterns flickering on the stoop",
        "whispers down the alley",
        "the old theater after dark",
        "a door that won't stay shut",
        "mist over the cemetery gate",
        "the city holds its breath",
        "a candle gutters out",
        "moonlight on wet pavement",
        "the long way home tonight",
        "something watching from the fog",
        "a knock at the witching hour",
        "the basement light won't turn on",
        "silhouettes against the moon",
        "the night the town went quiet",
    ],
    "thanksgiving": [
        "the long table set at last",
        "gathered in from the cold",
        "the smell of bread and woodsmoke",
        "everyone made it home",
        "grace before the meal",
        "the harvest safely in",
        "an empty chair remembered",
        "counting up the good years",
        "leaves down across the yard",
        "the first frost on the field",
        "hands held around the table",
        "a porch light left on",
        "the old farmhouse kitchen",
        "thankful for the small things",
        "the last warm afternoon",
        "cider on the back step",
        "the road that led us back",
        "a quiet word of thanks",
        "the fire and the family",
        "more than enough to share",
        "the year that gave us plenty",
        "candlelight and gratitude",
        "the harvest moon comes up",
        "home for one more autumn",
    ],
    "new_year": [
        "the clock turns to midnight",
        "the last page of the year",
        "fireworks over the harbor",
        "a clean white page ahead",
        "the countdown to a new start",
        "everything we leave behind",
        "the first morning of the year",
        "a promise made at midnight",
        "the city lights it all up",
        "one door closes, one opens",
        "the year we finally begin",
        "midnight on the river",
        "a brighter road from here",
        "the bells across the city",
        "what the new year holds",
        "the sky full of light",
        "we made it through the dark",
        "the dawn of something new",
        "letting the old year go",
        "the long night turns to gold",
        "a fresh start at last",
        "the glow over the skyline",
        "everything still possible",
        "the first light of the year",
    ],
    "valentines": [
        "the way you say my name",
        "two glasses and one candle",
        "slow dancing in the kitchen",
        "your hand still fits in mine",
        "the city quiet after midnight",
        "every song sounds like you",
        "coffee for two in the morning",
        "the look across the room",
        "staying up just to talk",
        "rain on the window, you here",
        "the first time, all over again",
        "your heartbeat through the night",
        "the long way home with you",
        "still my favorite hello",
        "wrapped up against the cold",
        "the note you left for me",
        "everything softer when you're near",
        "one more song before we sleep",
        "the warmth of your shoulder",
        "you and the city lights",
        "a slow kiss in the doorway",
        "all my tomorrows with you",
        "the candle burning low",
        "always coming back to you",
    ],
    "summer": [
        "sun on the water all day",
        "windows down, nowhere to be",
        "the long light of july",
        "salt air and bare feet",
        "golden hour on the pier",
        "lazy afternoon, no plans",
        "ice melting in the glass",
        "the last warm night of summer",
        "barefoot on the boardwalk",
        "chasing the sunset west",
        "a slow tide coming in",
        "shade under the old tree",
        "music drifting off the rooftop",
        "the city slows down for summer",
        "warm wind through the screen door",
        "everybody out by the water",
        "a cold drink and good company",
        "the smell of cut grass",
        "fireflies over the field",
        "no shoes, no hurry",
        "the open road in june",
        "afternoon rain then sun again",
        "stars out over the harbor",
        "summer holds on a little longer",
    ],
    "autumn": [
        "the first cold morning",
        "leaves letting go",
        "amber light through bare branches",
        "the long shadows of october",
        "woodsmoke on the evening air",
        "a sweater and a quiet road",
        "the last warm afternoon",
        "rain against the window",
        "fog over the still lake",
        "the season turning slow",
        "gold and rust along the path",
        "a candle as the days grow short",
        "geese crossing the grey sky",
        "the orchard after harvest",
        "mist in the early field",
        "the hush before winter",
        "tea while the rain comes down",
        "the maple burning red",
        "a walk through falling leaves",
        "the year breathing out",
        "lamplight in the early dark",
        "the wind picks up the leaves",
        "stillness in the cooling air",
        "one last look at the gold",
    ],
    "independence_day": [
        "the flag against the morning",
        "fireworks over the harbor",
        "the land that raised us",
        "freedom hard and bright",
        "voices raised together",
        "the long road to liberty",
        "red white and the open sky",
        "home of the brave tonight",
        "the river full of light",
        "a march down main street",
        "everything we were given",
        "the sound of the celebration",
        "standing for something true",
        "the price and the promise",
        "neighbors on the lawn",
        "sparks against the dark",
        "the anthem on the wind",
        "one nation under the stars",
        "the quiet after the fireworks",
        "grateful for this ground",
        "the dream still worth keeping",
        "lanterns on the water",
        "the cheer across the field",
        "free beneath the summer sky",
    ],
    "winter": [
        "first snow on the quiet street",
        "frost across the window",
        "the warm side of the glass",
        "snow falling without a sound",
        "a candle against the cold",
        "the long blue evening",
        "footprints filling with snow",
        "tea while the world goes white",
        "the hush of a snowy night",
        "bare trees under fresh snow",
        "the fire and the falling snow",
        "stillness in the cold air",
        "lamplight on the drifts",
        "the city soft and white",
        "wrapped up by the window",
        "the slow grey morning",
        "snow on the rooftops",
        "the quiet that winter brings",
        "a warm room, a cold sky",
        "ice on the branches",
        "the deep calm of midwinter",
        "everything resting under snow",
        "the last light on the snow",
        "winter holding its breath",
    ],
    "worship_seasonal": [
        "you are still good",
        "here in your presence",
        "every breath a praise",
        "your love never lets go",
        "be still and know",
        "grace upon grace",
        "you make all things new",
        "holy is your name",
        "i will trust you here",
        "your faithfulness remains",
        "come and have your way",
        "ancient words still true",
        "you are the steady ground",
        "lift my eyes to you",
        "mercy meets me here",
        "your light in the dark",
        "all my hope is you",
        "we lay it all down",
        "you are worthy still",
        "quiet my heart again",
        "the peace that you give",
        "you are near to me",
        "let everything praise",
        "in the waiting, you are good",
    ],
}

_GENERIC_SEEDS = [
    "a quiet morning",
    "lights across the water",
    "the long road home",
    "peace after the storm",
    "a candle in the window",
    "first light over the city",
    "memories of better days",
    "hope for the season ahead",
]

_TAGS_BASE = ["StateVergeMusic", "OriginalMusic", "PeacefulMusic"]


def _seeds(holiday_key: str, n: int) -> list[str]:
    bank = _SEED_BANKS.get(holiday_key) or _GENERIC_SEEDS
    out: list[str] = []
    i = 0
    while len(out) < n:
        base = bank[i % len(bank)]
        suffix = "" if i < len(bank) else f" (reprise {i // len(bank) + 1})"
        out.append(base + suffix)
        i += 1
    return out[:n]


def style_prompt(v: Variant) -> str:
    """Compose the Suno 'Style of Music' string from the variant spec."""
    parts = [
        v.genre,
        v.instrumentation,
        f"{v.mood} mood" if v.mood else "",
        f"{v.tempo_bpm} BPM" if v.tempo_bpm else "",
        v.time_sig,
        f"key of {v.key}" if v.key else "",
        f"in the style of {v.style_ref}" if v.style_ref else "",
    ]
    if v.intro:
        parts.append(f"intro: {v.intro}")
    if v.instrumental_only:
        parts.append("instrumental, no vocals")
    elif v.voice:
        parts.append(f"vocal: {v.voice}")
    return ", ".join(p for p in parts if p)


def negative_prompt(v: Variant) -> str:
    return ", ".join(v.exclude)


def lyric_brief(v: Variant, theme: str) -> str:
    """A short, on-theme lyric direction with section tags from the structure."""
    if v.instrumental_only:
        return (
            f"[Instrumental] Ambient companion soundscape for {v.holiday_label.lower()}. "
            f"Theme: {theme}. Mood: {v.mood}. "
            "Gentle background for rest, study, quiet company, or sleep. "
            "No vocals, no lyrics, no singing. "
            f"{v.intro or v.structure}"
        )
    sections = []
    for token in v.structure.replace("\u2192", "|").split("|"):
        token = token.strip()
        if not token:
            continue
        head = token.split("(")[0].strip()
        head = head.rstrip("0123456789 ").strip() or token
        sections.append(f"[{head}]")
    tag_line = " ".join(dict.fromkeys(sections)) if sections else "[Verse] [Chorus]"
    return (
        f"Theme: {theme}. {v.holiday_label} song, {v.mood}. "
        f"Singable, warm, never preachy. Section tags: {tag_line}"
    )


def song_title(v: Variant, theme: str, index: int) -> str:
    base = theme.split("(")[0].strip().title()
    return base


def build_song_packets(v: Variant, plan: SongPlan) -> list[dict[str, Any]]:
    """One generation packet per unique song (Suno custom-mode ready)."""
    seeds = _seeds(v.holiday_key, plan.unique_songs)
    style = style_prompt(v)
    negative = negative_prompt(v)
    packets: list[dict[str, Any]] = []
    for i, theme in enumerate(seeds, start=1):
        title = song_title(v, theme, i)
        packets.append(
            {
                "track_no": i,
                "title": title,
                "slug": f"{v.slug}_{i:02d}_{slugify(title)}",
                "style": style,
                "exclude_styles": negative,
                "instrumental": v.instrumental_only,
                "weirdness": 30,
                "style_influence": 70,
                "lyrics_prompt": lyric_brief(v, theme),
                "target_sec": plan.avg_song_sec,
                "voice": v.voice,
                "key": v.key,
                "tempo_bpm": v.tempo_bpm,
            }
        )
    return packets


def build_suno_packet(v: Variant, plan: SongPlan) -> dict[str, Any]:
    return {
        "holiday": v.holiday_key,
        "holiday_label": v.holiday_label,
        "variant": v.variant_key,
        "variant_name": v.name,
        "slug": v.slug,
        "instrumental_only": v.instrumental_only,
        "style": style_prompt(v),
        "exclude_styles": negative_prompt(v),
        "song_plan": plan.to_dict(),
        "songs": build_song_packets(v, plan),
        "suno_inbox_hint": "Download generated tracks into /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno",
    }


def _description(v: Variant, cfg: HolidayConfig) -> str:
    keywords = ", ".join(v.tags[:4])
    return (
        f"{v.youtube_title}\n\n"
        f"A {v.mood} {v.genre} set for {v.holiday_label.lower()} \u2014 "
        f"original music by {cfg.channel_name}.\n"
        f"{('Performed by ' + v.voice.split(' \u2014 ')[0] + '. ') if v.voice and not v.instrumental_only else ''}"
        f"Filmed across New York with real ferry & harbor footage, "
        f"woven with {v.holiday_label.lower()}-themed visuals.\n\n"
        f"For: rest \u00b7 reflection \u00b7 the {v.holiday_label.lower()} season \u00b7 long quiet evenings\n\n"
        f"\u2728 Written & produced with AI \u00b7 Real NYC footage \u00b7 No samples\n\n"
        f"\u2500\u2500\u2500\u2500\u2500\n"
        f"\u2728 All of {cfg.channel_name} \u2192 {cfg.channel_url}\n"
        f"\u2500\u2500\u2500\u2500\u2500\n\n"
        f"#StateVergeMusic #{slugify(v.holiday_label).replace('_', '')} "
        f"#{slugify(v.name).replace('_', '')} #{keywords.replace(', ', ' #').replace(' ', '')}"
    )


def build_batch_entry(v: Variant, plan: SongPlan, *, n_per_submit: int = 2,
                      chunk_size: int = 4) -> dict[str, Any]:
    """Convert a variant into a suno_batch_auto.py prompt entry (target mode).

    Output classifies into <library_root>/<category>/<category>_NNN.ext, so set
    ``category`` to the variant slug and ``--library-root`` to the suno inbox.
    """
    songs = build_song_packets(v, plan)
    variants_out: list[dict[str, Any]] = []
    for s in songs:
        desc = s["lyrics_prompt"]
        if s.get("exclude_styles"):
            desc = f"{desc} Avoid: {s['exclude_styles']}."
        if v.instrumental_only:
            desc = f"{desc} Strictly instrumental ambient bed — no vocals, no lyrics, no choir."
        variants_out.append({
            "prompt": desc,
            "style": s["style"],
            "title": s["title"],
        })
    return {
        "category": v.slug,
        "target": plan.unique_songs,
        "n_songs": n_per_submit,
        "no_vocals": v.instrumental_only,
        # Songs are instrumental or let Suno auto-write themed lyrics from the
        # per-song description, so bypass the vocal-catalog lyrics differentiator.
        "skip_lyrics_check": True,
        "wait_sec": 260,
        "chunk_size": chunk_size,
        "submit_gap": 8,
        "batch_delay": 45,
        "prompt_variants": variants_out,
    }


def youtube_metadata(v: Variant, cfg: HolidayConfig) -> dict[str, Any]:
    tags = list(dict.fromkeys([*v.tags, *_TAGS_BASE]))
    return {
        "holiday": v.holiday_key,
        "variant": v.variant_key,
        "title": v.youtube_title or f"{v.thumbnail_title} | {cfg.channel_name}",
        "description": _description(v, cfg),
        "tags": tags,
        "category": "Music",
        "thumbnail_title": v.thumbnail_title,
        "thumbnail_subtitle": v.thumbnail_subtitle,
        "channel_id": cfg.youtube_channel_id if hasattr(cfg, "youtube_channel_id") else cfg.raw.get("youtube_channel_id"),
        "pinned_comment": f"however your {v.holiday_label.lower()} is going this year \u2014 this one's for you. \U0001f54a",
    }
