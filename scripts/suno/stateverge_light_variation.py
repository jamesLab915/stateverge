"""Per-track musical variation for StateVerge Light Suno batch."""
from __future__ import annotations

NEGATIVE = (
    "No rap, no trap, no aggressive drums, no screaming vocals, no heavy metal, "
    "no distorted guitars, no EDM drops, no harsh sounds, no dark horror atmosphere, "
    "no explicit lyrics, no depressing ending, keep warm, keep hopeful, keep uplifting"
)

VOCAL_BASE = (
    "StateVerge Light original song, no covers, radio quality, "
    "healing encouragement, universal hope"
)

INSTRUMENTAL_BASE = (
    "StateVerge Light original instrumental, no vocals, no covers, "
    "sleep and study friendly, cinematic quality"
)

STYLE_BLOCKS: dict[str, str] = {
    "signature": (
        "Warm inspirational pop, soft piano, ambient textures, light strings, "
        "encouraging atmosphere, hopeful emotional, modern cinematic production"
    ),
    "manhattan_night": (
        "Night city lights, dreamy synthwave ambience, warm bass, gentle electronic drums, "
        "Manhattan late night, reflective emotional, modern cinematic pop"
    ),
    "ocean_healing": (
        "Peaceful ocean ambience, soft piano, warm acoustic guitar, sunset over the sea, "
        "healing atmosphere, slow build, spacious production"
    ),
    "faith_inspired": (
        "Faith inspired contemporary pop, soft piano, warm pads, universal encouragement, "
        "light worship influence, emotional cinematic build"
    ),
    "cinematic_power": (
        "Cinematic pop, piano driven, anthemic chorus, deep emotional storytelling, "
        "strong melodic hooks, inspirational atmosphere"
    ),
    "rainy_window": (
        "Soft piano, rain ambience, cozy atmosphere, late night reflections, "
        "minimal arrangement, healing mood, peaceful relaxing"
    ),
    "nyc_sunrise": (
        "Bright uplifting pop, warm acoustic guitar, light piano, morning atmosphere, "
        "new beginnings, hopeful optimistic, gentle cinematic textures"
    ),
    "ferry_journey": (
        "Ocean breeze atmosphere, soft piano, gentle strings, journey theme, "
        "hope beyond the horizon, peaceful reflective, cinematic emotional build"
    ),
    "city_lights_worship": (
        "Modern worship inspired pop, warm piano, ambient synth layers, city lights atmosphere, "
        "gentle emotional build, healing comforting, memorable chorus"
    ),
    "piano_instrumental": (
        "Solo piano, soft cinematic ambience, warm reverb, peaceful atmosphere, "
        "gentle emotional progression, sleep friendly, study friendly"
    ),
}

STYLE_ACCENT: dict[str, list[str]] = {
    "signature": [
        "intimate verse, wide chorus, soft gospel warmth",
        "piano-led ballad with string swell finale",
        "acoustic guitar layer in second verse",
        "ambient pad bed under gentle hook",
        "major-key sunrise lift in final chorus",
        "stripped first verse, full band on chorus",
        "Rhodes electric piano color in bridge",
        "subtle choir pad on last chorus only",
        "fingerpicked guitar intro, piano enters verse two",
        "cinematic drum brush entry at chorus one",
        "warm analog synth pad under verses",
        "cello countermelody in bridge section",
        "half-time feel on verse, full tempo chorus",
        "glockenspiel sparkle on hook",
        "reverse piano swell into chorus",
        "soft sidechain pulse, still gentle",
        "harmony stacks on chorus, solo verse",
        "tape-saturated piano, modern mix",
        "long reverb tail on final note",
        "call-and-response vocal ad-libs on outro",
    ],
    "manhattan_night": [
        "Lexington Ave neon reflection vibe",
        "FDR drive synth pad at 2 a.m.",
        "Brooklyn Bridge distant horn sample",
        "subway rumble texture under verse",
        "Times Square blur, intimate vocal center",
        "West Side Highway open-road feel",
        "rain on taxi window Foley layer",
        "lo-fi vinyl crackle, still hi-fi mix",
        "808 sub only on chorus, soft",
        "arpeggiated synth hook unique to this track",
        "distant sirens as ambient texture",
        "jazz club chord voicings in verse",
        "four-on-the-floor soft kick, not EDM",
        "modulated synth filter sweep pre-chorus",
        "mono-compatible bass, wide pads",
        "vocal doubler only on chorus words",
        "night bus ambience in intro",
        "minor verse, major chorus lift",
        "talk-box synth texture, subtle",
        "long fade on city noise tail",
    ],
    "ocean_healing": [
        "shoreline wave Foley, not overpowering",
        "nylon guitar fingerpicking pattern A",
        "seagull distant ambience once per verse",
        "tide-like sidechain on pads",
        "Hawaiian slack-key color, gentle",
        "sunset steel pan accent in bridge",
        "underwater reverb on piano only",
        "shell-shaker percussion, sparse",
        "open fifth guitar harmonics intro",
        "slow 6/8 waltz feel on verse",
        "string quartet swell, one time only",
        "acoustic 12-string layer chorus two",
        "beach bonfire crackle texture",
        "whale-song synth pad, very subtle",
        "lagoon echo delay on vocal",
        "coral reef bright major bridge",
        "distant ship bell single hit",
        "sand-walk percussion loop muted",
        "horizon-line melody on flute sample",
        "ebb-flow dynamics, loud chorus soft verse",
    ],
    "faith_inspired": [
        "hymn-like four-part harmony chorus",
        "organ pad subtle, not church-heavy",
        "call-and-response 'oh' vocal stack",
        "Psalm-inspired lyrical cadence",
        "communion-quiet verse dynamic",
        "sanctuary reverb, 3 second tail",
        "acoustic worship strum pattern",
        "tambourine on chorus two only",
        "gospel piano runs in bridge",
        "unison verse, harmony on chorus",
        "prayer whisper intro, full voice chorus",
        "candlelight intimate mix",
        "cathedral space on final chorus",
        "mandolin accent in verse two",
        "amen cadence ending",
        "scripture cadence 3/4 meter verse",
        "breath prayer pacing, slow intro",
        "uplift key change last chorus",
        "soft choir 'ah' pad, no lyrics",
        "testimony-style vocal delivery",
    ],
    "cinematic_power": [
        "trailer drum build into chorus",
        "power belting only on hook words",
        "orchestral hit accent pre-chorus",
        "staccato string ostinato verse",
        "brass stab on chorus downbeat",
        "epic timpani roll into final chorus",
        "whisper verse, full belt chorus",
        "electric guitar power chord, clean tone",
        "choir stack on anthem line",
        "808 sub drop into chorus one",
        "violin solo eight bars in bridge",
        "double-time feel last chorus",
        "riser FX two bars before hook",
        "stadium clap layer, very low",
        "key change + whole step last chorus",
        "piano octaves driving pre-chorus",
        "cinematic impact, no horror",
        "vocal run on final hook",
        "snare march into bridge",
        "orchestral outro, no vocals last 8 bars",
    ],
    "rainy_window": [
        "rain on glass loop, cozy level",
        "fireplace crackle under piano",
        "single candle flicker sound once",
        "jazz ballad chord extensions",
        "muted trumpet accent, one phrase",
        "upright bass bowed in bridge",
        "vinyl warmth, lo-fi corner",
        "tea-kettle whistle far background",
        "slow rubato verse, steady chorus",
        "close-mic piano, room sound",
        "minor seventh voicings throughout",
        "thunder roll far away, once",
        "blanket-heavy low end, soft",
        "page-turn Foley in intro",
        "whispered vocal first eight bars",
        "harmonica accent, bluesy gentle",
        "clock tick sparse, metronome soft",
        "window-open wind texture",
        "resolve to major on final chord",
        "rain fades out last 10 seconds",
    ],
    "nyc_sunrise": [
        "rooftop birdsong sample intro",
        "coffee shop morning ambience",
        "banjo-accent folk pop color",
        "Central Park breeze in pads",
        "sunbeam synth arp ascending",
        "brushed snare breakfast feel",
        "major pentatonic hook melody",
        "bike bell sample once per verse",
        "newspaper rustle texture muted",
        "golden hour EQ on master bus",
        "handclap chorus, sunny vibe",
        "ukulele layer verse two",
        "subway distant, morning rush",
        "optimistic key, B major brightness",
        "farmer market fiddle accent",
        "steam whistle ship horn soft",
        "jogger footstep rhythm muted",
        "cloud-parting string swell",
        "smile in vocal tone, not cheesy",
        "daybreak fade-in from silence",
    ],
    "ferry_journey": [
        "ferry horn sample, single note",
        "deck sway 3/4 meter gentle",
        "Hudson River wind texture",
        "gull cry ambient once",
        "engine hum low under verse",
        "Statue of Liberty bell metaphor mix",
        "rope creak Foley in bridge",
        "compass motif on glockenspiel",
        "harbor fog pad on intro",
        "wave slap against hull rhythm",
        "binoculars POV lyrical mood",
        "departure whistle, arrival calm",
        "accordion folk color, subtle",
        "horizon synth lead melody",
        "passenger chatter murmur muted",
        "anchor chain clink one hit",
        "sunset gold on final chorus",
        "starboard-side stereo pan journey",
        "lighthouse beam synth sweep",
        "dock bump gentle at outro",
    ],
    "city_lights_worship": [
        "worship pad stack, urban not rural",
        "skyline silhouette in mix mood",
        "delayed guitar shimmer verse",
        "congregation clap simulation soft",
        "electric piano worship voicing",
        "prayer meeting intimacy verse",
        "stadium worship size on chorus only",
        "ambient city hum under pad",
        "hallelujah vocal stack, tasteful",
        "neon cross metaphor, no literal",
        "Brooklyn worship loft reverb",
        "synth bass worship groove gentle",
        "spontaneous worship vocal ad-lib outro",
        "scripture echo delay on hook",
        "night prayer tempo, slow build",
        "daybreak hope key change",
        "unity clap on bar four chorus",
        "ambient prayer bowl once",
        "testimony bridge, spoken word optional",
        "city rooftop worship finale",
    ],
    "piano_instrumental": [
        "left-hand Alberti bass pattern",
        "right-hand singing melody top line",
        "pedal sustain throughout, lyrical",
        "sparse high register verse",
        "full chord middle register chorus",
        "deceptive cadence in bridge",
        "rubato intro, tempo steady main",
        "octave doubling on melody peak",
        "minor key reflective opening",
        "major key resolution ending",
        "impressionist harmony colors",
        "minimalist repeat with variation",
        "ballade slow sixteenth arpeggios",
        "nocturne-style middle section",
        "study-session even dynamics",
        "sleep-friendly no sudden peaks",
        "felt piano soft attack sample",
        "grand piano bright mix variant",
        "rain ambience under piano soft",
        "long decay reverb tail ending",
    ],
}

VOCAL_TEXTURES = [
    "breathy intimate female vocal, close mic",
    "clear warm alto vocal, sincere delivery",
    "soft soprano vocal, gentle and bright",
    "whisper-to-full voice dynamic arc",
    "conversational female vocal, natural phrasing",
    "emotive but restrained female vocal",
    "angelic layered harmonies on chorus",
    "solo female vocal, no doubles in verse",
    "slightly raspy warm vocal, authentic",
    "youthful hopeful female vocal",
    "mature comforting female vocal",
    "narrative storytelling vocal tone",
    "prayer-like soft vocal delivery",
    "confident gentle belt on hook only",
    "ASMR-soft vocal intro, opens up chorus",
    "gospel-leaning soulful female vocal, calm",
    "folk-pop airy female vocal",
    "cinematic vocal with long vowels",
    "spoken-word phrase in bridge, then sing",
    "duet harmony with self on final chorus",
]

KEY_HINTS = [
    "C major, bright and open",
    "G major, warm uplift",
    "D major, anthemic lift",
    "A major, sunny hope",
    "E major, energetic chorus",
    "F major, gentle warmth",
    "B flat major, cozy glow",
    "A minor to C major lift",
    "E minor to G major lift",
    "D minor to F major lift",
    "C major with modal interchange",
    "G major folk-pop tonality",
    "F major lullaby color",
    "D major cinematic pop",
    "B minor to D major hope",
    "E flat major rich warmth",
    "A major worship brightness",
    "C major pentatonic hook",
    "F sharp minor reflective verse",
    "modulate up half step final chorus",
]

TEMPO_FEEL = [
    "slow ballad feel",
    "mid-tempo groove",
    "gentle sway 3/4",
    "steady 4/4 walking pace",
    "half-time verse, full-time chorus",
    "rubato intro then steady",
    "syncopated soft pop rhythm",
    "straight eighth feel, relaxed",
    "laid-back behind-the-beat vocal",
    "pushing slightly ahead on chorus",
    "waltz-time healing pulse",
    "downtempo chill, not sleepy",
    "moderate gospel sway",
    "cinematic slow build tempo",
    "morning brisk but gentle",
    "night-drive steady pulse",
    "ferry rocking 6/8 feel",
    "rainy day slow contemplation",
    "sunrise accelerating energy",
    "power pop driving chorus only",
]

MUSIC_TWISTS = [
    "soft piano and acoustic guitar, {bpm} BPM, intimate verse memorable chorus",
    "gentle piano with warm ambient pads, {bpm} BPM, cinematic calm",
    "acoustic fingerpicking with soft strings, {bpm} BPM, healing atmosphere",
    "piano-led with light cello, {bpm} BPM, emotional restrained",
    "sparse piano and pad swells, {bpm} BPM, meditative sincere",
    "acoustic guitar and soft Rhodes, {bpm} BPM, warm neo-pop feel",
    "piano ballad, {bpm} BPM, reverent peaceful",
    "gentle strummed guitar with piano chords, {bpm} BPM, uplifting chorus",
    "soft piano arpeggios and light strings, {bpm} BPM, long-form listening",
    "acoustic and piano duet, {bpm} BPM, authentic unhurried",
    "warm piano with distant ambient texture, {bpm} BPM, cinematic hope",
    "minimal piano motif with soft guitar, {bpm} BPM, contemplative",
    "piano and nylon guitar, {bpm} BPM, graceful encouraging",
    "soft grand piano with string bed, {bpm} BPM, professional production",
    "gentle acoustic pop, {bpm} BPM, memorable hook radio-ready",
    "piano with gospel warmth, {bpm} BPM, soulful calm",
    "piano and soft pad drones, {bpm} BPM, night session",
    "bright acoustic morning feel, {bpm} BPM, hopeful major",
    "reflective piano mood, {bpm} BPM, minor lift chorus",
    "sunrise piano swell, {bpm} BPM, gentle triumphant ending",
    "soft synth pads and piano, {bpm} BPM, dreamy night pop",
    "light electronic beat, {bpm} BPM, not EDM, still soft",
    "orchestral strings only on chorus, {bpm} BPM, verse bare",
    "upright bass and brush drums, {bpm} BPM, jazz-pop gentle",
    "mandolin and piano duo, {bpm} BPM, folk healing",
    "harp gliss intro, piano main, {bpm} BPM, ethereal",
    "muted trumpet and piano, {bpm} BPM, rainy jazz tint",
    "celesta sparkle and piano, {bpm} BPM, lullaby adult",
    "banjo-accent acoustic, {bpm} BPM, sunrise folk",
    "accordion and piano, {bpm} BPM, ferry folk journey",
    "worship pad and piano, {bpm} BPM, city lights sacred",
    "solo piano only, {bpm} BPM, instrumental focus",
    "piano with ocean Foley bed, {bpm} BPM, coastal healing",
    "synthwave bass soft, {bpm} BPM, Manhattan night tint",
    "power pop drums soft, {bpm} BPM, anthem chorus",
    "rain Foley and piano, {bpm} BPM, window mood",
    "choir pad and piano, {bpm} BPM, faith inspired",
    "ferry horn motif piano, {bpm} BPM, journey theme",
    "city ambience pad, {bpm} BPM, urban worship",
    "felt piano intimate, {bpm} BPM, sleep-study safe",
]


def bpm_for_slot(slot: int) -> int:
    return 68 + (slot * 11) % 41


def build_variant_brief(
    style_key: str,
    slot: int,
    song_title: str,
    *,
    instrumental: bool = False,
) -> tuple[str, str]:
    """Return unique (style_line, prompt_line) for one catalog slot."""
    idx = slot % 20
    bpm = bpm_for_slot(slot)
    twist = MUSIC_TWISTS[slot % len(MUSIC_TWISTS)].format(bpm=bpm)
    accent = STYLE_ACCENT[style_key][idx]
    tempo = TEMPO_FEEL[slot % len(TEMPO_FEEL)]
    key_hint = KEY_HINTS[slot % len(KEY_HINTS)]
    base = STYLE_BLOCKS[style_key]

    if instrumental:
        style = (
            f"{base}, {accent}, {twist}, {key_hint}, {tempo}, "
            f"unique track {idx + 1} of 20, distinct melody motif, {NEGATIVE}"
        )
        prompt = (
            f"{INSTRUMENTAL_BASE}, title theme: {song_title}, "
            f"{accent}, {twist}, {key_hint}, {tempo}, "
            f"must sound clearly different from other tracks in this album"
        )
        return style, prompt

    vocal = VOCAL_TEXTURES[slot % len(VOCAL_TEXTURES)]
    style = (
        f"{base}, {vocal}, {accent}, {twist}, {key_hint}, {tempo}, "
        f"unique song {idx + 1} of 20, distinct hook melody, {NEGATIVE}"
    )
    prompt = (
        f"{VOCAL_BASE}, {vocal}, title theme: {song_title}, "
        f"{accent}, {twist}, {key_hint}, {tempo}, "
        f"original English lyrics, clearly different melody and arrangement from other songs"
    )
    return style, prompt


def style_fingerprint(style: str) -> str:
    return " ".join(style.lower().split())
