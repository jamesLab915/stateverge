#!/usr/bin/env python3
"""Build the Suno v6 free-tier promo catalog (2026-09 mass-production window).

Generates scripts/suno/stateverge_suno_v6_promo_catalog.json — a standalone
catalog (NOT wired into any existing build_*.py) covering seven content lines
that had no batch-JSON coverage yet:

  1. sv_stock_en_general_v1        — English general stock/background pop
  2. zhangziwei_stock_general_v1   — Mandarin general stock (Zhang Ziwei persona)
  3. sv_worship_en_stock_v1        — English dark gothic Christian worship
                                      (2026-09 brief correction; was gentle/non-gothic)
  4. sv_worship_zh_v1              — Mandarin dark gothic Christian worship
                                      (2026-09 brief correction; was gentle agents/music_v2_zh spec)
  5. sv_devotional_en_v1           — English devotional / quiet-time companion
  6. zhangziwei_devotional_zh_v1   — Mandarin devotional (Zhang-Ziwei-adjacent)
  7. sv_light_piano_late_night_v1  — instrumental late-night piano
  8. sv_release_en_v1              — English dark cathartic anthemic pop
                                      (2026-09 addition: "inner scream / release" theme)
  9. sv_release_zh_v1              — Mandarin dark cathartic anthemic pop
                                      (2026-09 addition: same theme, unbranded StateVerge
                                      Mandarin sub-line — see the comment above its section
                                      for why it does not use the zhangziwei_ prefix)

2026-09 brief correction (categories 3 and 4 only): the user corrected the
brief mid-execution — these two categories must be dark gothic Christian
worship (cathedral reverb, industrial percussion, gospel choir, cinematic
dark hymn), not gentle contemporary worship. This is a DIFFERENT, unrelated
catalog from the repo's existing gothic worship pipeline
(build_gothic_worship_catalog.py + gothic_worship_themes.py +
stateverge_gothic_worship_supplement_catalog.json, an 8-base-song/400-target
catalog) — that pipeline is left untouched. The GOTH_EN_*/GOTH_ZH_* title and
lyric-line banks below were authored fresh and cross-checked against that
file's titles + gothic_worship_themes.py's lyric_seed_lines for overlap (see
_check_gothic_supplement_overlap() in main()); none match. Categories 1, 2,
5, 6, 7 are unchanged by this correction.

Schema matches what scripts/suno/suno_batch_auto.py actually consumes (verified
by reading that file + stateverge_light_albums.json + zhang_ziwei_album_01.json
+ build_gothic_worship_catalog.py, which is the repo's own precedent for the
"submit N -> wait -> download N -> immediately submit next N" pacing via the
`chunk_size` field read at suno_batch_auto.py:1255):
category, style, prompt, title, no_vocals, n_songs, wait_sec, target,
submissions_per_round, submit_gap, batch_delay, chunk_size, batch_version,
prompt_variants (list of {title, prompt, style, lyrics?}).

Pacing (2026-09 user requirement): 20 songs per round, download, then
IMMEDIATELY submit the next 20 — no idle wait beyond what generation/download
actually takes. This is implemented by setting chunk_size=20 and batch_delay=0
on every entry: suno_batch_auto.py's chunked loop in `_run_target` already
polls for generation completion (wait_for_generation loops every 5s and
returns as soon as ready, it does not sleep a fixed timer) and only inserts
`time.sleep(batch_delay)` between rounds when batch_delay > 0 — so
batch_delay=0 removes all inter-round idle time. wait_sec is kept high (a
polling deadline / safety ceiling), not a fixed sleep.

Differentiation (2026-09 user requirement): every template that previously
cycled a small word bank (period < target) causing verbatim-repeated hook
lines every N songs has been rewritten so each substituted slot is either
(a) directly indexed into a bank sized >= target (a bijection over
range(target), so it can never alias), or (b) built from two independently
indexed banks combined via divmod so bank_a_size * bank_b_size >= target
(also a bijection over range(target)). Every line that used to be 100%
identical across all songs in a category (no substitution at all) has been
converted to a divmod-combined line so it now differs on every single song.
Titles were already individually crafted per song (drawn from per-category
title banks, no counter-suffix pattern like "Name · 001") — unchanged here.

Deliberately NOT touching stateverge_light_albums.json / stateverge_vocal_albums.json /
stateverge_music_v3_zh_catalog.json — all three are fully regenerated (overwritten) by
their own build_*.py whenever their generate_*.sh wrapper runs, so hand edits there
would be silently discarded on the next run of those scripts.
"""
from __future__ import annotations

import json
from pathlib import Path

from lyrics_differentiation import find_duplicate_lines, overlap_too_high, validate_catalog

SCRIPT_DIR = Path(__file__).parent
OUT = SCRIPT_DIR / "stateverge_suno_v6_promo_catalog.json"

POLLUTION_GUARD_EN = (
    "No rap, no trap, no aggressive drums, no screaming vocals, no heavy metal, "
    "no distorted guitars, no EDM drops, no harsh sounds, no dark horror atmosphere, "
    "no explicit lyrics, no depressing ending, keep warm, keep hopeful, keep uplifting"
)

COMMON_DEFAULTS = dict(
    n_songs=1,
    wait_sec=900,
    submissions_per_round=20,
    submit_gap=8,
    chunk_size=20,
    batch_delay=0,
    batch_version="suno_v6_promo_2026_09",
)


# ─────────────────────────────────────────────────────────────────────────────
# 1. English general stock/background pop — "StateVerge Stock"
# ─────────────────────────────────────────────────────────────────────────────
EN_STOCK_TITLES = [
    "Keep Going Gentle", "Quiet Momentum", "Wide Open Sky", "Steady Light",
    "Simple Grace Notes", "Bright Side Up", "Slow Morning Win", "Gentle Forward Motion",
    "Soft Landing", "Open Road Calm", "Warm Static", "Second Wind",
    "Clear Horizon", "Low Light High Hope", "Better Weather Coming", "Still Standing Soft",
    "Kind Return", "Quiet Confidence", "Long Way Lighter", "Undone and Okay",
    "New Page Old Song", "Gentle Reset", "Patient Bloom", "Even Keel", "Soft Launch",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "Long Exhale", "Small Brave Thing", "Steady Hands Tonight", "Where the Light Lands",
    "Almost There Calm", "Gentle Traffic Hum", "Quiet Engine Running", "Soft Static Morning",
    "Held Together Well", "One More Green Light", "Easy Does It Now", "Bright Enough For Now",
    "Warm Front Coming", "Slow Clap for Today", "Still Worth It", "New Shoes Old Road",
    "Gentle Uptick", "Quiet Victory Lap", "Soft Spoken Strong", "Better By Morning",
    "Even the Slow Days", "Kind of Alright", "Quiet Hum Rising", "Simple Kind of Sure",
    "Open Window Optimism",
]
EN_STOCK_SCENES = [
    "city rooftop at dusk", "quiet café window", "harbor at first light", "train platform after midnight",
    "garden bench in soft rain", "porch light on a slow evening", "riverside walk before sunrise",
    "attic room with warm lamp light", "quiet kitchen table", "open highway at blue hour",
    "corner bookstore in the rain", "laundromat hum at night", "bus window daydream",
    "backyard string lights", "empty gym at dawn", "subway platform quiet hour",
    "motel neon glow", "farmers market early light", "stairwell echo calm", "parking lot stars",
    "ferry deck breeze", "hallway light left on", "desk lamp late study", "balcony city hum",
    "empty diner booth",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "early morning bus stop", "quiet stairwell landing", "empty parking garage", "corner window seat",
    "back porch at first frost", "rooftop laundry line", "quiet elevator ride up", "morning fog on the street",
    "late shift break room", "wet pavement after rain", "quiet library reading room", "gas station at 3am",
    "open field just past the fence", "small town main street", "quiet waiting room chairs", "morning jog empty trail",
    "parked car in the driveway", "quiet stoop at dusk", "hallway light under the door", "empty swimming pool deck",
    "morning market stall", "quiet chapel side door", "half-lit hardware store aisle", "roadside diner counter",
    "quiet dock at low tide",
]
EN_STOCK_INSTR = [
    "soft piano and acoustic guitar", "warm Rhodes and light strings", "fingerpicked guitar and gentle pads",
    "piano and cello duet", "acoustic guitar with brushed drums", "warm synth pads and piano",
    "nylon guitar and soft strings", "piano led with light percussion",
]
EN_STOCK_VOCAL = [
    "breathy intimate female vocal, close mic", "warm restrained male vocal, close mic",
    "clear warm alto vocal, sincere delivery", "soft tenor vocal, understated",
]
EN_STOCK_KEYS = ["C major", "G major", "D major", "A major", "F major", "E major"]

# Directly-indexed banks (size == 25 == target): each index i maps 1:1 to a
# distinct value, so a line built from EN_STOCK_HOPE[i] alone can never repeat
# across the 25 songs in this category, regardless of what else is in the line.
EN_STOCK_LEAD = [
    "A quiet start before the noise", "One more try before the light", "A steady breath before the day",
    "A simple plan before the rush", "A soft reset before the climb", "A short pause before the sprint",
    "A calm beat before the crowd", "A clean slate before the storm", "A slow build before the win",
    "A small spark before the blaze", "A gentle nudge before the leap", "One last look before the door",
    "A careful step before the stage", "A steady hand before the test", "A quiet nod before the start",
    "A held breath before the reveal", "A soft knock before the news", "A last check before the road",
    "A brief hush before the cheer", "A warm-up lap before the race", "One small win before the rest",
    "A patient wait before the call", "A steady climb before the view", "A short walk before the talk",
    "A soft light before the dawn",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "A quiet plan before the leap", "A soft word before the goodbye", "A steady voice before the room",
    "A short prayer before the flight", "A calm nod before the news", "A slow smile before the reveal",
    "A brave face before the call", "A warm hand before the cold", "A clear head before the choice",
    "A kind word before the door", "A steady pulse before the start", "A short list before the day",
    "A quiet hope before the dawn", "A firm grip before the climb", "A soft click before the light",
    "A last stretch before the finish", "A slow nod before the yes", "A steady beat before the verse",
    "A clean sheet before the plan", "A warm coat before the cold", "A quiet vow before the vows",
    "A short breath before the leap", "A soft hum before the song", "A steady eye before the shot",
    "A calm hand before the wheel",
]
EN_STOCK_HOPE = [
    "Steady", "Calm", "Bright", "Clear", "Kind", "Quiet", "Strong", "Gentle", "Warm", "Still",
    "Easy", "True", "Whole", "Free", "Soft", "Open", "Sure", "Near", "Light", "Wide",
    "Slow", "Real", "Plain", "Right", "Deep",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "Brave", "Honest", "Patient", "Faithful", "Grounded", "Tender", "Hopeful", "Humble", "Solid", "Vivid",
    "Resolute", "Content", "Serene", "Radiant", "Earnest", "Constant", "Ready", "Present", "Grateful", "Genuine",
    "Steadfast", "Mellow", "Golden", "Clearheaded", "Unshaken",
]
EN_STOCK_VERB = [
    "carries on", "keeps going", "finds its way", "holds the line", "moves forward",
    "stays the course", "opens up", "settles in", "catches on", "comes around",
    "holds on steady", "pulls me through", "shows up again", "breaks through slow", "steadies right out",
    "follows all the way", "rings out true", "stands its ground", "keeps its time", "leans in close",
    "keeps the faith", "holds on fast", "keeps a steady pace", "finds solid ground", "stays honest still",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "finds the right rhythm", "waits its turn out", "trusts the slow build", "leans into the light",
    "steadies the whole room", "answers back kindly", "keeps its promise quiet", "warms up the cold start",
    "clears its own path", "holds the door open", "rides out the static", "counts every small win",
    "stretches toward morning", "settles the old debt", "turns the volume down", "keeps its footing sure",
    "waits out the weather", "leans on what's true", "gathers its own light", "moves at its own pace",
    "answers the long wait", "holds steady through static", "keeps time with the heart", "finds room to breathe",
    "stands in its own light",
]
EN_STOCK_PLACE = [
    "the block", "the skyline", "the platform", "the highway", "the rooftop",
    "the harbor", "the station", "the avenue", "the coastline", "the corner",
    "the bridge", "the pier", "the boulevard", "the terrace", "the crossing",
    "the causeway", "the overpass", "the promenade", "the marina", "the turnpike",
    "the alleyway", "the courtyard", "the trainyard", "the wharf", "the parkway",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "the rail yard", "the switchback road", "the tidepool", "the cul-de-sac", "the loading dock",
    "the footbridge", "the breakwater", "the rest stop", "the trailhead", "the quay",
    "the switchyard", "the overlook", "the causeway bend", "the tollbooth", "the crosswalk",
    "the trestle", "the depot", "the turnabout", "the seawall", "the roundabout",
    "the sidetrack", "the pull-off", "the landing", "the byway", "the flyover",
]
# 5x5 divmod-combined banks: pool_a[i//5] + pool_b[i%5] gives 25 unique
# sentences even though only 10 short phrases were authored per line.
EN_STOCK_PRECHORUS_A = [
    "I don't need the whole map", "I don't need every answer", "I don't need the loud version",
    "I don't need a perfect plan", "I don't need to know it all",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "I don't need the final word", "I don't need a guarantee", "I don't need it figured out",
    "I don't need the certain thing", "I don't need to see it all",
]
EN_STOCK_PRECHORUS_B = [
    "just the next street light", "just the next right step", "just one more green light",
    "just a little more daylight", "just the next small sign",
]
EN_STOCK_BRIDGE_A = [
    "Maybe good isn't loud", "Maybe brave isn't loud", "Maybe strong isn't loud",
    "Maybe sure isn't loud", "Maybe whole isn't loud",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "Maybe true isn't loud", "Maybe kind isn't loud", "Maybe steady isn't loud",
    "Maybe patient isn't loud", "Maybe honest isn't loud",
]
EN_STOCK_BRIDGE_B = [
    "maybe it's this", "this quiet thing right here", "it's just this, plainly",
    "this one small step", "this steady breath instead",
]
EN_STOCK_V2_A = [
    "Second thoughts get quieter", "My doubts get a little quieter", "The noise starts to fade out",
    "My worries lose their volume", "The rush starts to slow down",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "My hesitation gets quieter", "The static starts to settle", "The pressure starts to ease",
    "My nerves lose their edge", "The clutter starts to clear",
]
EN_STOCK_V2_B = [
    "the longer that I walk", "the further that I go", "the longer that I stay",
    "the more that I let go", "the longer I keep still",
]
# These four were previously 100% static tails (same wording in every one of
# the 25 songs, just glued onto a varying lead word) — that passes the
# exact-line-duplicate check (since the lead word differs) but still reads as
# a near-duplicate 6+ word shared phrase. Banked as 5x5 combos so the whole
# clause differs song to song, not just the word in front of it.
EN_STOCK_V1TAIL_A = [
    "thoughts like morning traffic", "thoughts like a slow train", "thoughts like early rush hour",
    "thoughts like a quiet commute", "thoughts like a long stairwell",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "thoughts like a late train", "thoughts like a slow tide", "thoughts like an early ferry",
    "thoughts like a long hallway", "thoughts like a quiet elevator",
]
EN_STOCK_V1TAIL_B = [
    "slow to start but sure to move", "slow to wake but steady once it does",
    "slow off the mark but sure of the way", "slow to open up but sure to arrive",
    "slow at first but never turning back",
]
EN_STOCK_CHORUS_TAIL_A = [
    "that's all I'm asking for", "that's the only ask tonight", "that's as much as I need",
    "that's the whole of my request", "that's all this really takes",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "that's the whole of tonight's ask", "that's as much as I'm asking", "that's the only thing I need",
    "that's all this song requires", "that's enough to hold onto",
]
EN_STOCK_CHORUS_TAIL_B = [
    "tonight", "right now", "today", "this time", "for now",
]
EN_STOCK_FINAL_TAIL_A = [
    "and that's enough for now", "and that's plenty for tonight", "and that already carries me",
    "and that's as far as today goes", "and that's all I needed to hear",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "and that's plenty for right now", "and that already steadies me", "and that's as far as tonight goes",
    "and that's all I needed today", "and that carries me through",
]
EN_STOCK_FINAL_TAIL_B = [
    "still", "somehow", "again", "at last", "for today",
]
EN_STOCK_V2TAIL_A = [
    "doesn't rush me", "isn't in a hurry", "won't push me faster",
    "takes its own time", "never rushes anyone",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "doesn't hurry the sunrise", "isn't chasing the clock", "won't skip a single step",
    "takes its own sweet time", "never rushes the healing",
]
EN_STOCK_V2TAIL_B = [
    "and neither should I", "so I won't either", "and I'm learning not to either",
    "and I don't have to either", "so neither will I",
]
EN_STOCK_OUTRO_A = [
    "fading into ordinary light", "settling into an ordinary glow", "easing into the ordinary hour",
    "folding back into ordinary light", "dissolving into an ordinary evening",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "folding into an ordinary hush", "settling into an ordinary calm", "easing into an ordinary quiet",
    "dissolving into an ordinary rest", "fading into an ordinary peace",
]
EN_STOCK_OUTRO_B = [
    "one more time", "same as always", "nothing more to it", "just like that", "quiet as ever",
]


def _en_stock_lyrics(i: int, title: str, scene: str) -> str:
    lead = EN_STOCK_LEAD[i]
    h1 = EN_STOCK_HOPE[i]
    # h2/p2/v2 each use a DIFFERENT offset (not the same +N for all three) so
    # the second chorus line's (h,p,v) triple can never land on the same
    # index for all three components — which would make it textually
    # identical to some OTHER song's first chorus line (which always uses
    # one shared index for h1/p1/v1).
    # 2026-09 expansion: the +offset % 25 below is a bijective permutation
    # ONLY over range(25) — it must stay untouched for i < 25 so those
    # already-downloaded songs' lyrics remain byte-identical. For the new
    # indices (25-49) it is re-run as the SAME permutation shape confined to
    # the new 25-slot sub-range (offset by +25), which guarantees h2/v2/p2
    # for new songs only ever draw from the new (indices 25-49) bank entries
    # — so they can never collide with anything an old-range song produced,
    # and remain a bijection among themselves.
    if i < 25:
        h2 = EN_STOCK_HOPE[(i + 7) % 25]
        v2 = EN_STOCK_VERB[(i + 19) % 25]
        p2 = EN_STOCK_PLACE[(i + 13) % 25]
    else:
        j = i - 25
        h2 = EN_STOCK_HOPE[25 + (j + 7) % 25]
        v2 = EN_STOCK_VERB[25 + (j + 19) % 25]
        p2 = EN_STOCK_PLACE[25 + (j + 13) % 25]
    v1 = EN_STOCK_VERB[i]
    p1 = EN_STOCK_PLACE[i]
    pre = f"{EN_STOCK_PRECHORUS_A[i // 5]}, {EN_STOCK_PRECHORUS_B[i % 5]}"
    bridge1 = f"{EN_STOCK_BRIDGE_A[i // 5]}, {EN_STOCK_BRIDGE_B[i % 5]}"
    v2lead = f"{EN_STOCK_V2_A[i // 5]} {EN_STOCK_V2_B[i % 5]}"
    v1tail = f"{EN_STOCK_V1TAIL_A[i // 5]}, {EN_STOCK_V1TAIL_B[i % 5]}"
    chorus_tail = f"{EN_STOCK_CHORUS_TAIL_A[i // 5]} {EN_STOCK_CHORUS_TAIL_B[i % 5]}"
    final_tail = f"{EN_STOCK_FINAL_TAIL_A[i // 5]} {EN_STOCK_FINAL_TAIL_B[i % 5]}"
    v2tail = f"{EN_STOCK_V2TAIL_A[i // 5]}, {EN_STOCK_V2TAIL_B[i % 5]}"
    outro = f"{EN_STOCK_OUTRO_A[i // 5]}, {EN_STOCK_OUTRO_B[i % 5]}"
    return (
        f"[Verse 1]\n{lead}, {scene} still holds its breath\n"
        f"{h1} {v1tail}\n\n"
        f"[Pre-Chorus]\n{pre}\n\n"
        f"[Chorus]\n{h1} on {p1}, it {v1}\n"
        f"{h2} on {p2}, it {v2}\n"
        f"{title}, {chorus_tail}\n\n"
        f"[Verse 2]\n{v2lead}\n"
        f"{scene} {v2tail}\n\n"
        f"[Bridge]\n{bridge1}\n"
        f"{h1.lower()} and unhurried, {v2}\n\n"
        f"[Final Chorus]\n{h1} on {p1}, it {v1}\n"
        f"{h2} on {p2}, it {v2}\n"
        f"{title}, {final_tail}\n\n"
        f"[Outro]\n{scene}, {outro}"
    )


def build_en_stock_general(target: int = 25) -> dict:
    assert len(EN_STOCK_TITLES) >= target and len(EN_STOCK_SCENES) >= target
    assert len(EN_STOCK_LEAD) >= target and len(EN_STOCK_HOPE) >= target
    assert len(EN_STOCK_VERB) >= target and len(EN_STOCK_PLACE) >= target
    variants = []
    for i in range(target):
        title = EN_STOCK_TITLES[i % len(EN_STOCK_TITLES)]
        scene = EN_STOCK_SCENES[i % len(EN_STOCK_SCENES)]
        instr = EN_STOCK_INSTR[i % len(EN_STOCK_INSTR)]
        vocal = EN_STOCK_VOCAL[i % len(EN_STOCK_VOCAL)]
        key = EN_STOCK_KEYS[i % len(EN_STOCK_KEYS)]
        bpm = 68 + (i * 7) % 44
        # 2026-09 expansion: "unique song N of <catalog_count>" is prompt/style
        # TEXT that gets submitted to Suno — it must stay frozen at the OLD
        # catalog size (25) for already-downloaded indices (i < 25) so their
        # style string stays byte-identical; only new indices (i >= 25) show
        # the new total.
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"StateVerge Stock original song, no covers, radio quality, general background music, "
            f"versatile mood, universal warmth, {vocal}, title theme: {title}, scene: {scene}, "
            f"{instr}, {bpm} BPM, {key}, bright and open, mid-tempo groove, original English lyrics, "
            f"clearly different melody and arrangement from other songs"
        )
        style = (
            f"Warm general-purpose pop, {instr}, encouraging atmosphere, versatile background use, "
            f"{vocal}, scene: {scene}, {bpm} BPM, {key}, unique song {i+1} of {catalog_count}, distinct hook melody, "
            f"{POLLUTION_GUARD_EN}"
        )
        variants.append({
            "title": f"StateVerge Stock EN — {title}",
            "prompt": prompt,
            "style": style,
            "lyrics": _en_stock_lyrics(i, title, scene),
        })
    base = variants[0]
    return {
        "category": "sv_stock_en_general_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge Stock — English General",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 2. Mandarin general stock — Zhang Ziwei persona, secular, 2000s golden era
# ─────────────────────────────────────────────────────────────────────────────
ZH_STOCK_IMAGES = [
    "路灯", "高架桥", "地铁", "车窗", "天桥", "街角", "霓虹灯", "凌晨街道",
    "末班车", "列车", "公路", "渡轮", "码头", "海风", "雨", "云层",
    "晨光", "星光", "日出", "黄昏", "行李箱", "老照片", "信件", "长椅", "旧地图",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "巷口", "屋檐", "站台", "候车室", "月台", "老街", "红绿灯", "斑马线", "自动扶梯", "天台",
    "老巷子", "旧钟楼", "老站台", "站牌", "候车亭", "路口", "老巷口", "旧仓库", "老码头", "渔港",
    "老街灯", "旧车站", "老月台", "旧信箱", "旧公园",
]
ZH_STOCK_TITLES = [
    "路灯还亮", "高架晚风", "地铁末班", "车窗外", "天桥上的风", "街角来信", "霓虹与我",
    "凌晨还醒", "末班车灯", "列车往北", "公路尽头", "渡口潮声", "码头的信",
    "海风不老", "雨后城市", "云上的光", "晨光未凉", "星光还在", "日出以前",
    "黄昏来信", "行李箱轻", "老照片里", "没寄的信", "长椅上的人", "旧地图新路",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "巷口的灯", "屋檐下的雨", "站台风起", "候车室的光", "月台再见", "老街的风", "红绿灯下", "斑马线尽头",
    "扶梯向上", "天台的风", "巷子深处", "钟楼旧梦", "站台旧事", "站牌还在", "候车亭的夜", "路口等你",
    "旧仓库的光", "码头旧梦", "渔港来信", "街灯不熄", "车站告别", "月台旧梦", "信箱还满", "公园长谈", "巷尾灯火",
]
ZH_STOCK_STYLE_KEYS = ["城市民谣", "励志流行", "夜晚城市感"]

# 5x5 divmod-combined banks for lines that were previously 100% identical
# across all 25 songs in this category.
ZH_STOCK_V1B_A = [
    "我把脚步放轻", "我把呼吸放慢", "我把心情放轻", "我把声音放低", "我把脚步收住",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "我把眼神放软", "我把力气收着", "我把话放轻", "我把心事收好", "我把脚步再放慢",
]
ZH_STOCK_V1B_B = ["怕吵醒这座城市的夜", "怕打扰这座城市的梦", "怕惊动这座城市的静", "怕吵醒一整座安静的城", "怕打断这条街的呼吸"]
ZH_STOCK_TAIL_A = [
    "总有一天会到达", "总有一天会平静", "总有一天会明白", "总有一天会释怀", "总有一天会靠岸",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "总有一天会看开", "总有一天会习惯", "总有一天会释然", "总有一天会想通", "总有一天会好起来",
]
ZH_STOCK_TAIL_B = ["哪怕现在还差一点点", "哪怕现在还没准备好", "哪怕现在还在路上", "哪怕现在还有点远", "哪怕现在还差一步"]
ZH_STOCK_V2_A = [
    "有人在等", "有人还没睡", "有人刚出发", "有人正赶路", "有人已到站",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "有人正下班", "有人刚回家", "有人还在路上", "有人正等车", "有人刚下车",
]
ZH_STOCK_V2_B = ["有人已经出发", "有人还在等待", "有人才刚醒来", "有人正要出门", "有人刚好经过"]
ZH_STOCK_BRIDGE_A = [
    "不急", "不催", "不赶", "不慌", "不躁",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "不拖", "不逼", "不烦", "不吼", "不怨",
]
ZH_STOCK_BRIDGE_B = ["慢慢来", "慢慢走", "慢慢等", "慢慢学", "慢慢懂"]


def _zh_stock_bpm(i: int) -> int:
    bucket = i % 3
    if bucket == 0:
        return 72 + (i * 3) % 21  # 城市民谣 72-92
    if bucket == 1:
        return 90 + (i * 5) % 21  # 励志流行 90-110
    return 80 + (i * 4) % 21  # 夜晚城市感 80-100


def _zh_stock_lyrics(i: int, title: str, image: str) -> str:
    v1b = f"{ZH_STOCK_V1B_A[i // 5]}，{ZH_STOCK_V1B_B[i % 5]}"
    tail = f"{ZH_STOCK_TAIL_A[i // 5]}，{ZH_STOCK_TAIL_B[i % 5]}"
    v2 = f"{ZH_STOCK_V2_A[i // 5]}，{ZH_STOCK_V2_B[i % 5]}"
    bridge = f"{ZH_STOCK_BRIDGE_A[i // 5]}，{ZH_STOCK_BRIDGE_B[i % 5]}"
    return (
        f"[Verse 1]\n{image}还在原地，像没说完的一句话\n"
        f"{v1b}\n\n"
        f"[Pre-Chorus]\n如果{image}会说话，会不会也想家\n\n"
        f"[Chorus]\n{title}，我没有停下\n"
        f"{image}记得我走过的路，也记得我没说的话\n"
        f"{tail}\n\n"
        f"[Verse 2]\n{v2}\n"
        f"{image}见过太多故事，也见过我这一个\n\n"
        f"[Bridge]\n{bridge}\n"
        f"{image}不催我，我也不催自己\n\n"
        f"[Final Chorus]\n{title}，我没有停下\n"
        f"{image}记得我走过的路，也记得我没说的话\n\n"
        f"[Outro]\n{image}还亮着，像一句留给明天的话"
    )


def build_zh_stock_general(target: int = 25) -> dict:
    assert len(ZH_STOCK_IMAGES) >= target and len(ZH_STOCK_TITLES) >= target
    variants = []
    for i in range(target):
        image = ZH_STOCK_IMAGES[i % len(ZH_STOCK_IMAGES)]
        title = ZH_STOCK_TITLES[i % len(ZH_STOCK_TITLES)]
        style_key = ZH_STOCK_STYLE_KEYS[i % len(ZH_STOCK_STYLE_KEYS)]
        bpm = _zh_stock_bpm(i)
        # 2026-09 expansion: freeze "unique song N of <catalog_count>" at the
        # OLD catalog size (25) for already-downloaded indices (i < 25).
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"Ziwei Zhang brand male vocal, warm baritone, storytelling Mandarin verse, "
            f"restrained emotional chorus, no vocal showoff, 2000s {style_key} pop, {bpm} BPM, "
            f"piano and acoustic guitar, light strings on chorus, real drum kit chorus, "
            f"central image: {image}, title theme: {title}, cinematic city night feel, "
            f"original fictional artist, StateVerge Music, unique melody and lyrics for this song only, "
            f"distinct chorus hook, do not reuse hooks from other tracks"
        )
        style = (
            f"StateVerge Music, original fictional Mandarin artist, 2000s Chinese {style_key}, "
            f"professional production, Mandarin lyrics, Ziwei Zhang, unique song {i+1} of {catalog_count}, "
            f"warm tape saturation"
        )
        variants.append({
            "title": f"{title} — StateVerge ZH Stock",
            "prompt": prompt,
            "style": style,
            "lyrics": _zh_stock_lyrics(i, title, image),
        })
    base = variants[0]
    return {
        "category": "zhangziwei_stock_general_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "张子维 · 国语通用金曲",
        "artist": "张子维 Ziwei Zhang",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 3. English dark gothic Christian worship (2026-09 brief correction — was
#    previously gentle/non-gothic; rewritten below to a cathedral-reverb,
#    industrial-percussion, gospel-choir, cinematic-dark-hymn aesthetic).
#
#    NOTE: this is deliberately a fresh, unrelated title/lyric set — NOT a
#    reuse of build_gothic_worship_catalog.py / gothic_worship_themes.py /
#    stateverge_gothic_worship_supplement_catalog.json (that pipeline is its
#    own separate 8-base-song/400-target catalog and is left untouched).
#    Every title and lyric line below was checked against that file's 8
#    titles and gothic_worship_themes.py's 32 lyric_seed_lines for overlap
#    (see verify step in main()) — none match.
# ─────────────────────────────────────────────────────────────────────────────
GOTH_EN_SCENES = [
    "crumbling bell tower", "flooded stone crypt", "burnt cathedral nave", "rusted iron gate",
    "ash-covered graveyard", "storm-lashed spire", "candlelit catacomb", "shattered stained glass hall",
    "rain-soaked chancel steps", "collapsed choir loft", "thorn-wrapped altar", "moonless chapel yard",
    "cracked bell foundry", "smoke-filled sanctuary", "frost-bitten cloister", "wind-torn confessional",
    "charred pew rows", "flood-lit baptistery", "broken organ pipes", "torch-lit ossuary",
    "storm cellar chapel", "hollow monastery hall", "burned scripture room", "iron-barred vestry",
    "black-veiled sanctuary",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "weathered stone reliquary", "collapsed transept arch", "wind-scoured bell chamber", "flooded undercroft",
    "broken rosary chapel", "storm-battered narthex", "ash-strewn cloister garden", "cracked baptismal font",
    "burnt hymnal loft", "shattered rood screen", "moss-covered tomb hall", "iron-locked vestibule",
    "crumbling stone lectern", "flood-scarred apse", "torch-lit crypt stair", "wind-torn processional path",
    "broken altar rail", "storm-drenched churchyard", "ash-choked reliquary vault", "rust-caked chancel gate",
    "hollowed monastery well", "candle-drowned side chapel", "frost-cracked tomb lid", "smoke-veiled high altar",
    "storm-shattered belfry",
]
GOTH_EN_TITLES = [
    "Black Veil Hosanna", "Crimson Communion", "Bell Tower Requiem", "Thorncrown Hallelujah",
    "Midnight Liturgy", "Iron Gate Psalm", "Obsidian Altar", "Bone Orchard Hymn",
    "Nave of Ash", "Wraith and Wonder", "Gravestone Amen", "Chained to the Cross",
    "Sackcloth Hallelujah", "Catacomb Gospel", "Widow's Chancel", "Ashfall Doxology",
    "Rusted Halo", "Vespers in the Fog", "Cathedral of Bones", "Requiem for the Living",
    "Judgment Bell", "Coal Black Grace", "Sepulcher Song", "Storm Cross", "Charcoal Hallelujah",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above). Cross-checked
    # against stateverge_gothic_worship_supplement_catalog.json's 8 titles + gothic_worship_themes.py's
    # SONGS titles for overlap — none match (see _check_gothic_supplement_overlap()).
    "Ruined Doxology", "Ember Hymnal", "Stone Absolution", "Broken Chancel Hymn", "Wraithbound Vespers",
    "Ashen Communion", "Cracked Reliquary", "Storm Vestry", "Hollow Sanctus", "Torn Psalter",
    "Bell Iron Requiem", "Ruined Transept Hymn", "Burnt Rosary Song", "Grave Iron Amen", "Weathered Sanctus",
    "Rusted Chancel Bell", "Charred Vestibule Hymn", "Candle Iron Vigil", "Ossuary Hallelujah", "Splintered Cross Hymn",
    "Storm Doxology", "Bone Choir Vigil", "Ashfall Vespers", "Cracked Bell Amen", "Hollow Ossuary Song",
]
GOTH_EN_VOCAL = [
    "haunting alto vocal, cracked and vulnerable", "deep reverent baritone, restrained and weary",
    "raw soprano vocal, trembling and sincere", "hushed tenor vocal, worn and penitent",
]
GOTH_EN_KEYS = ["D minor", "A minor", "E minor", "G minor", "C minor"]
GOTH_EN_VIRTUE = [
    "Mercy", "Grace", "Redemption", "Deliverance", "Atonement", "Communion", "Absolution",
    "Resurrection", "Sanctuary", "Reverence", "Penitence", "Salvation", "Benediction",
    "Consecration", "Devotion", "Contrition", "Intercession", "Sovereignty", "Providence",
    "Faithfulness", "Righteousness", "Steadfastness", "Covenant", "Glory", "Dominion",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "Humility", "Surrender", "Repentance", "Forgiveness", "Trust", "Hope", "Refuge", "Fortitude",
    "Vigilance", "Sacrifice", "Endurance", "Compassion", "Longsuffering", "Holiness", "Majesty",
    "Testimony", "Witness", "Restoration", "Renewal", "Perseverance", "Humbleness", "Stillness",
    "Watchfulness", "Wholeness", "Constancy",
]
GOTH_EN_VERB = [
    "burns through the dark", "rises from the ash", "breaks every chain", "kneels in the ruin",
    "walks through the storm", "bleeds into the dawn", "stands in the wreckage", "waits in the tomb",
    "carries the cross", "answers from the deep", "echoes through stone", "shatters the silence",
    "holds through the fire", "lingers in the smoke", "climbs from the grave", "endures the trial",
    "remains in the wreckage", "reaches through iron", "outlasts the storm", "survives the flood",
    "answers the bell", "returns from the dust", "stays through the ruin", "rises past the wreckage",
    "conquers the grave",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "rises from the wreckage", "kneels in the wreckage", "answers through the ash", "breaks the iron chain",
    "stands beneath the bell", "waits beneath the arch", "endures the falling ash", "climbs beyond the ruin",
    "carries the broken cross", "walks through the ashfall", "holds against the storm", "answers past the grave",
    "rebuilds the fallen stone", "outlasts the collapse", "shelters in the ruin", "reaches past the wreckage",
    "remains beneath the ash", "burns past the sorrow", "kneels beneath the storm", "gathers up the embers",
    "steadies the trembling hand", "carries the last candle", "waits out the collapse", "answers the last bell",
    "rises past the ashes",
]
GOTH_EN_PLACE = [
    "the bell tower", "the burned nave", "the flooded crypt", "the broken spire", "the ash yard",
    "the iron gate", "the shattered glass", "the stone steps", "the choir loft", "the thorn altar",
    "the moonless yard", "the cracked foundry", "the smoke-filled hall", "the frost cloister",
    "the torn confessional", "the charred pew", "the lit baptistery", "the broken organ",
    "the torch ossuary", "the storm cellar", "the hollow hall", "the burned scripture room",
    "the iron vestry", "the veiled sanctuary", "the ruined chancel",
]
GOTH_EN_PRE_A = [
    "I don't bring a clean robe", "I don't bring a steady voice", "I don't bring an easy prayer",
    "I don't bring unbroken hands", "I don't bring a whole heart",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "I don't bring a whole prayer", "I don't bring dry eyes", "I don't bring a firm faith",
    "I don't bring clean hands", "I don't bring an unbroken voice",
]
GOTH_EN_PRE_B = [
    "just ash and an open door", "just a cracked and honest hymn", "just the wreckage I still carry",
    "just a knee bent in the dark", "just what the fire left behind",
]
GOTH_EN_BRIDGE_A = [
    "So let the ruin", "So let the ashes", "So let the wreckage",
    "So let the silence", "So let this broken nave",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "So let the embers", "So let the iron", "So let the storm",
    "So let the hollow", "So let this cracked bell",
]
GOTH_EN_BRIDGE_B = [
    "be where the mercy enters", "be a kind of altar", "still hold a hymn",
    "still carry a prayer", "still be called holy",
]
GOTH_EN_V2_A = [
    "No stained glass left unbroken", "No choir robe unstained", "No bell left uncracked",
    "No candle left unburned", "No pew left standing straight",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "No altar left unbroken", "No cross left unbent", "No hymn left unsung",
    "No psalm left unread", "No lantern left unlit",
]
GOTH_EN_V2_B = [
    "for this to still be worship", "for the mercy to still come", "for the hymn to still rise",
    "for grace to still find me", "for this to still count as prayer",
]
GOTH_EN_SETTLE_A = [
    "the storm finally breaks open", "the silence finally cracks", "the dark finally kneels down",
    "the ruin finally goes quiet", "the smoke finally clears",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "the ashes finally settle", "the wreckage finally stills", "the iron finally cools",
    "the bell finally quiets", "the embers finally dim",
]
GOTH_EN_SETTLE_B = ["here", "at last", "tonight", "for now", "once more"]
GOTH_EN_WAIT_A = [
    "was already kneeling here", "had already walked through fire", "was already in the wreckage",
    "had already broken the chains", "was already past the grave",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "was already in the ashes", "had already carried the cross", "was already past the storm",
    "had already knelt in ruin", "was already beneath the bell",
]
GOTH_EN_WAIT_B = [
    "before I ever asked for it", "before I ever came undone", "before I ever said a prayer",
    "before I ever reached the door", "before I ever knew the cost",
]
GOTH_EN_STAND_A = [
    "right in the ash and iron", "right where the bell still tolls", "right through the storm and stone",
    "right in this burned-out nave", "right at this broken altar",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "right beneath the broken bell", "right where the ashes settle", "right through the iron and rain",
    "right in this hollow nave", "right past the shattered gate",
]
GOTH_EN_STAND_B = ["tonight", "even now", "still", "at last", "this time"]
GOTH_EN_GROUND_A = [
    "this is still hallowed ground", "this counts as hallowed ground", "this is consecrated still",
    "this feels like sacred ruin", "this is enough of an altar",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "this is still consecrated ash", "this counts as sacred ruin", "this remains hallowed stone",
    "this is enough of a shrine", "this still feels like an altar",
]
GOTH_EN_GROUND_B = ["too", "still", "again", "for me", "somehow"]
GOTH_EN_ALONE_A = [
    "and the dark does not win", "and the grave stays empty", "and the chains fall open",
    "and the silence finally answers", "and the ruin still sings",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "and the embers do not fade", "and the iron finally gives", "and the storm finally answers",
    "and the bell still rings true", "and the wreckage still sings",
]
GOTH_EN_ALONE_B = ["tonight", "anymore", "here", "after all", "not now"]
GOTH_EN_QUIET_A = [
    "and the hush inside the stone", "and the weight inside the wreckage", "and the ache inside the ash",
    "and the quiet inside the ruin", "and the peace inside the storm",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "and the ache inside the iron", "and the hush inside the embers", "and the weight inside the bell",
    "and the calm inside the storm", "and the peace inside the ash",
]
GOTH_EN_QUIET_B = ["too", "still", "as well", "even now", "once more"]
GOTH_EN_OUTRO_A = [
    "still ash, still Yours", "still broken, still Yours", "still standing, still Yours",
    "still kneeling, still Yours", "still burning, still Yours",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "still ember, still Yours", "still hollow, still Yours", "still iron, still Yours",
    "still ruin, still Yours", "still watching, still Yours",
]
GOTH_EN_OUTRO_B = ["after all", "no matter what", "just the same", "come what may", "and grateful"]
GOTH_EN_SMALL_A = [
    "in the ash and iron", "in the storm and stone", "in the wreck and ruin",
    "in the smoke and silence", "in the dark and dust",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "in the bell and iron", "in the ash and embers", "in the storm and ruin",
    "in the stone and shadow", "in the wreck and ember",
]
GOTH_EN_SMALL_B = ["is still", "still counts as", "never stops being", "is already", "remains"]

POLLUTION_GUARD_GOTHIC_EN = (
    "No rap, no trap, no EDM drops, no explicit lyrics, no blasphemy, no gore, no self-harm "
    "content, no political content, no horror-movie sound effects, no screaming vocals, keep it "
    "reverent dark gothic Christian worship, redemptive arc, cathedral not horror film"
)


def _en_gothic_worship_lyrics(i: int, title: str, scene: str) -> str:
    h1 = GOTH_EN_VIRTUE[i]
    v1 = GOTH_EN_VERB[i]
    # 2026-09 expansion: same bijection-preservation approach as
    # _en_stock_lyrics() above — the +10 % 25 offset is a permutation ONLY
    # over range(25) and must stay untouched for i < 25 (already-downloaded
    # songs). For i >= 25 it is re-applied confined to the new 25-slot
    # sub-range (offset by +25) so h2/v2 for new songs only ever draw from
    # the new bank entries — never colliding with old-range output.
    if i < 25:
        h2 = GOTH_EN_VIRTUE[(i + 10) % 25]
        v2 = GOTH_EN_VERB[(i + 10) % 25]
    else:
        j = i - 25
        h2 = GOTH_EN_VIRTUE[25 + (j + 10) % 25]
        v2 = GOTH_EN_VERB[25 + (j + 10) % 25]
    pre = f"{GOTH_EN_PRE_A[i // 5]}, {GOTH_EN_PRE_B[i % 5]}"
    bridge1 = f"{GOTH_EN_BRIDGE_A[i // 5]} {GOTH_EN_BRIDGE_B[i % 5]}"
    v2lead = f"{GOTH_EN_V2_A[i // 5]} {GOTH_EN_V2_B[i % 5]}"
    settle = f"{GOTH_EN_SETTLE_A[i // 5]} {GOTH_EN_SETTLE_B[i % 5]}"
    wait = f"{GOTH_EN_WAIT_A[i // 5]}, {GOTH_EN_WAIT_B[i % 5]}"
    stand = f"{GOTH_EN_STAND_A[i // 5]} {GOTH_EN_STAND_B[i % 5]}"
    ground = f"{GOTH_EN_GROUND_A[i // 5]} {GOTH_EN_GROUND_B[i % 5]}"
    alone = f"{GOTH_EN_ALONE_A[i // 5]} {GOTH_EN_ALONE_B[i % 5]}"
    quiet = f"{GOTH_EN_QUIET_A[i // 5]} {GOTH_EN_QUIET_B[i % 5]}"
    outro = f"{GOTH_EN_OUTRO_A[i // 5]}, {GOTH_EN_OUTRO_B[i % 5]}"
    small = f"{GOTH_EN_SMALL_A[i // 5]}, {GOTH_EN_SMALL_B[i % 5]}"
    return (
        f"[Verse 1]\nAt the {scene}, {settle}\n"
        f"{h1} {wait}\n\n"
        f"[Pre-Chorus]\n{pre}\n\n"
        f"[Chorus]\n{h1} {v1}, {stand}\n"
        f"{h2} {v2}, {ground}\n"
        f"{title}, {alone}\n\n"
        f"[Verse 2]\n{v2lead}\n"
        f"Just the {scene}, {quiet}\n\n"
        f"[Bridge]\n{bridge1}\n"
        f"{h1.lower()} {small} {h1.lower()}\n\n"
        f"[Final Chorus]\n{h1} {v1}, {stand}\n"
        f"{h2} {v2}, {ground}\n\n"
        f"[Outro]\n{title}, {outro}"
    )


def build_en_worship(target: int = 25) -> dict:
    assert len(GOTH_EN_SCENES) >= target and len(GOTH_EN_TITLES) >= target
    assert len(GOTH_EN_VIRTUE) >= target and len(GOTH_EN_VERB) >= target
    variants = []
    for i in range(target):
        scene = GOTH_EN_SCENES[i % len(GOTH_EN_SCENES)]
        title = GOTH_EN_TITLES[i % len(GOTH_EN_TITLES)]
        vocal = GOTH_EN_VOCAL[i % len(GOTH_EN_VOCAL)]
        key = GOTH_EN_KEYS[i % len(GOTH_EN_KEYS)]
        bpm = 62 + (i * 3) % 40  # 62-102, slow verse building into a soaring dark chorus
        # 2026-09 expansion: freeze "unique song N of <catalog_count>" at the
        # OLD catalog size (25) for already-downloaded indices (i < 25).
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"StateVerge Dark Worship original song, no covers, radio quality, dark gothic Christian "
            f"worship, cathedral reverb, industrial percussion, gospel choir, cinematic dark hymn, "
            f"{vocal}, title theme: {title}, scene: {scene}, {key}, {bpm} BPM, slow verse building into "
            f"a soaring dark chorus, original English lyrics, clearly different melody and arrangement "
            f"from other songs"
        )
        style = (
            f"Dark gothic Christian worship, cathedral reverb, industrial percussion, gospel choir, "
            f"cinematic dark hymn, {scene} atmosphere, {key}, {bpm} BPM, {vocal}, unique song {i+1} of "
            f"{catalog_count}, distinct hook melody, {POLLUTION_GUARD_GOTHIC_EN}"
        )
        variants.append({
            "title": f"StateVerge Worship EN — {title}",
            "prompt": prompt,
            "style": style,
            "lyrics": _en_gothic_worship_lyrics(i, title, scene),
        })
    base = variants[0]
    return {
        "category": "sv_worship_en_stock_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge Worship — English Dark Gothic",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 4. Mandarin dark gothic Christian worship (2026-09 brief correction — was
#    previously the gentle agents/music_v2_zh "worship" genre spec, bpm
#    60-74). Baseline kept as the starting reference (see
#    agents/music_v2_zh/genres.py:60-71 and agents/music_v3_zh/constants.py's
#    "worship" entries) but the mood, imagery, and phrasing below are newly
#    written toward a dark/gothic/cathedral aesthetic — NOT a literal
#    translation of the English GOTH_EN_* vocabulary above. This is a fresh
#    title/lyric set, unrelated to and non-overlapping with
#    stateverge_gothic_worship_supplement_catalog.json (which has no Mandarin
#    content at all) and to build_gothic_worship_catalog.py.
# ─────────────────────────────────────────────────────────────────────────────
GOTH_ZH_TITLES = [
    "荆棘下的赞美", "灰烬中的复活", "破碎圣所", "十架下的悔改", "钟楼下的黑夜",
    "荒野祭坛", "深渊中的怜悯", "炉火炼诗", "残烛敬拜", "尘土中的荣耀",
    "暗夜圣殿", "铁链下的自由", "哭墙前的祷告", "荒原诗篇", "断墙上的微光",
    "圣灰的祷告", "荒芜中的赞美诗", "黑袍诗班", "墓前的复活颂", "苦杯与恩典",
    "破碎的哈利路亚", "暗夜守望诗", "灰烬圣歌", "风暴中的十架", "荒野里的钟声",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above). Cross-checked
    # against stateverge_gothic_worship_supplement_catalog.json's 8 titles + gothic_worship_themes.py's
    # SONGS titles for overlap — none match (see _check_gothic_supplement_overlap()).
    "炉灰赞美诗", "断钟安魂曲", "荒原十架颂", "枯骨圣殿", "残烛悔改诗",
    "铁链下的复活", "焦土祭坛颂", "裂钟哈利路亚", "暗夜十架诗", "灰烬中的圣殿",
    "荒野哭墙诗", "断碑前的祷告", "残垣圣歌", "幽谷十架颂", "苦杯悔改诗",
    "暗黑圣灰诗篇", "破窗前的赞美", "枯骨复活颂", "荒野钟声诗", "铁链圣殿",
    "焦土悔改颂", "断墙前的赞美诗", "暗夜哭墙", "灰烬十架诗", "残烛圣殿颂",
]
GOTH_ZH_IMAGES = [
    "灰烬", "荆棘", "钟声", "尘土", "炉火", "铁链", "石阶", "哭墙", "断墙", "圣灰",
    "黑袍", "墓碑", "苦杯", "荒野", "风暴", "残烛", "十架", "深渊", "枯骨", "破窗",
    "裂钟", "焦土", "断碑", "幽谷", "残垣",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "残壁", "废墟", "钟楼", "圣坛", "祭坛", "圣殿", "墓穴", "石棺", "枯枝", "冷灰",
    "断柱", "旧钟", "残碑", "荒冢", "枯井", "冷雨", "残雪", "暗巷", "空殿", "旧祭坛",
    "残烛台", "破钟", "老教堂", "荒祭坛", "断桥",
]
GOTH_ZH_V1B_A = [
    "不是因为不痛", "不是因为不怕", "不是因为不苦", "不是因为已经好了", "不是因为不再流泪",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "不是因为不累", "不是因为不困", "不是因为不怕黑", "不是因为已经痊愈", "不是因为不曾崩溃",
]
GOTH_ZH_V1B_B = ["是因为祢仍在废墟里同在", "是因为祢仍在黑夜里守望", "是因为祢仍在灰烬里动工", "是因为祢仍未离开这祭坛", "是因为祢仍在锁链外等我"]
GOTH_ZH_PRE_A = [
    "不需要完整的诗篇", "不需要干净的双手", "不需要止住的眼泪", "不需要走完的悔改", "不需要走出的荒野",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "不需要漂亮的祷告", "不需要说得清楚", "不需要假装坚定", "不需要止住的颤抖", "不需要完美的悔改",
]
GOTH_ZH_PRE_B = ["只要这一声破碎的呼求", "只要这一次跪下的勇气", "只要这一句还在颤抖的话", "只要这一点没熄灭的火", "只要这一步走向祭坛的路"]
GOTH_ZH_V2_A = [
    "不是每一次都能站稳", "不是每一次都敢靠近", "不是每一次都不惧怕", "不是每一次都听得清楚", "不是每一次都甘心跪下",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "不是每一次都能开口", "不是每一次都撑得住", "不是每一次都不怀疑", "不是每一次都记得起", "不是每一次都不动摇",
]
GOTH_ZH_V2_B = ["为什么黑夜这样漫长", "为什么锁链还没断开", "为什么钟声这样沉重", "为什么灰烬还没开出花", "为什么十架这样沉默"]
GOTH_ZH_BRIDGE1_A = [
    "不逃", "不躲", "不装作无事", "不再假装坚强", "不再独自扛起",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "不哭喊", "不勉强", "不假笑", "不再硬扛", "不再假装无恙",
]
GOTH_ZH_BRIDGE1_B = ["不硬撑到底", "不假装痊愈", "不催促复活", "不掩饰伤口", "不粉饰废墟"]
GOTH_ZH_BRIDGE2_A = [
    "破碎也是一种", "眼泪也是一种", "跪下也是一种", "沉默也是一种", "废墟也是一种",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "崩溃也是一种", "颤抖也是一种", "疲惫也是一种", "沉沦也是一种", "无力也是一种",
]
GOTH_ZH_BRIDGE2_B = ["被恩典触碰的方式", "被怜悯覆盖的方式", "被十架接住的方式", "被祢记念的方式", "被恩典重建的方式"]
GOTH_ZH_CHORUS_TAIL_A = [
    "就算钟声还在滴血", "就算灰烬还没冷却", "就算十架还很沉重", "就算荒野还看不到边", "就算锁链还没松开",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "就算废墟还没清理", "就算伤口还在渗血", "就算祭坛还是冷的", "就算祷告还很破碎", "就算黑夜还没退去",
]
GOTH_ZH_CHORUS_TAIL_B = ["复活已经先到", "怜悯已经先到", "恩典已经先来", "光已经先照进废墟", "救赎已经在路上"]


def _zh_gothic_worship_lyrics(i: int, title: str) -> str:
    img1 = GOTH_ZH_IMAGES[i]
    # 2026-09 expansion: same bijection-preservation approach as
    # _en_stock_lyrics() above — the +11 % 25 offset is a permutation ONLY
    # over range(25) and must stay untouched for i < 25 (already-downloaded
    # songs). For i >= 25 it is re-applied confined to the new 25-slot
    # sub-range (offset by +25) so img2 for new songs only ever draws from
    # the new bank entries — never colliding with old-range output.
    if i < 25:
        img2 = GOTH_ZH_IMAGES[(i + 11) % 25]
    else:
        j = i - 25
        img2 = GOTH_ZH_IMAGES[25 + (j + 11) % 25]
    v1b = f"{GOTH_ZH_V1B_A[i // 5]}，{GOTH_ZH_V1B_B[i % 5]}"
    pre = f"{GOTH_ZH_PRE_A[i // 5]}，{GOTH_ZH_PRE_B[i % 5]}"
    v2 = f"{GOTH_ZH_V2_A[i // 5]}，{GOTH_ZH_V2_B[i % 5]}"
    bridge1 = f"{GOTH_ZH_BRIDGE1_A[i // 5]}，{GOTH_ZH_BRIDGE1_B[i % 5]}"
    bridge2 = f"{GOTH_ZH_BRIDGE2_A[i // 5]}，{GOTH_ZH_BRIDGE2_B[i % 5]}"
    chorus_tail = f"{GOTH_ZH_CHORUS_TAIL_A[i // 5]}，{GOTH_ZH_CHORUS_TAIL_B[i % 5]}"
    return (
        f"[Verse 1]\n{img1}还压在心上，膝盖却先弯了下来\n"
        f"{v1b}\n\n"
        f"[Pre-Chorus]\n{pre}\n\n"
        f"[Chorus]\n{title}，恩典没有缺席\n"
        f"{img2}都记得，我不是在废墟里独行\n"
        f"{chorus_tail}\n\n"
        f"[Verse 2]\n{v2}\n"
        f"但{img1}教会我，恩典比黑夜更深\n\n"
        f"[Bridge]\n{bridge1}\n"
        f"{bridge2}\n\n"
        f"[Final Chorus]\n{title}，恩典没有缺席\n"
        f"{img2}都记得，我不是在废墟里独行\n\n"
        f"[Outro]\n{img1}仍在，恩典仍在"
    )


def build_zh_worship(target: int = 25) -> dict:
    assert len(GOTH_ZH_TITLES) >= target and len(GOTH_ZH_IMAGES) >= target
    variants = []
    for i in range(target):
        title = GOTH_ZH_TITLES[i % len(GOTH_ZH_TITLES)]
        bpm = 58 + (i * 4) % 36  # 58-94, pushed darker/wider than the 60-74 gentle baseline
        vocal = "haunting Mandarin alto vocal, cracked and reverent" if i % 2 == 0 else "deep Mandarin baritone vocal, weary and reverent"
        # 2026-09 expansion: freeze "unique song N of <catalog_count>" at the
        # OLD catalog size (25) for already-downloaded indices (i < 25).
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"Mandarin dark gothic worship song titled {title}. reverent dark gothic Mandarin worship "
            f"ballad, cathedral reverb, industrial percussion, gospel choir, cinematic dark hymn, "
            f"{vocal}, piano, distorted organ pad, tolling bell samples, ambient texture, {bpm} BPM, "
            f"theme: {title}, minor key, gentle-to-soaring emotional build, sincere and unhurried, "
            f"natural fluent Mandarin, memorable dark chorus hook, professional radio quality, "
            f"no political content, no blasphemy, no gore, unique melody and lyrics only"
        )
        style = (
            f"StateVerge Dark Worship, Mandarin vocal, dark gothic Christian worship, cathedral "
            f"reverb, industrial percussion, gospel choir, cinematic dark hymn, piano, tolling bell, "
            f"minor key, {bpm} BPM, professional production, unique song {i+1} of {catalog_count}"
        )
        variants.append({
            "title": title,
            "prompt": prompt,
            "style": style,
            "lyrics": _zh_gothic_worship_lyrics(i, title),
        })
    base = variants[0]
    return {
        "category": "sv_worship_zh_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge 暗黑敬拜 · 华语",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 5. English devotional / quiet-time companion — quieter & sparser than worship
# ─────────────────────────────────────────────────────────────────────────────
EN_DEVO_TITLES = [
    "Quiet Pages", "Still This Morning", "A Slow Amen", "Soft Word for Today", "Between the Verses",
    "Morning Light Reading", "A Pause to Listen", "Unhurried Grace", "Just This Page", "Ten Quiet Minutes",
    "A Breath Before the Word", "Still Small Room", "Underline This", "A Gentle Margin", "Read Slowly Here",
    "The Quiet Before Amen", "One Verse, One Breath", "A Table for Reflection", "Soft Light, Open Book",
    "Where I Sit and Listen", "A Still Small Hour", "Marginalia of Grace", "The Unhurried Page",
    "A Quiet Room to Read In", "Settling Into Stillness",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "A Soft Page Turning", "This Quiet Verse", "One Small Amen", "The Unhurried Hour", "A Gentle Underline",
    "Where the Light Falls Soft", "A Quiet Breath of Scripture", "Between Two Quiet Lines", "The Slow Reading",
    "A Single Candle's Reading", "This Still Small Page", "A Quiet Table for Two", "The Margin's Rest",
    "A Slow Amen Again", "Where Stillness Reads", "The Book Left Open", "A Quiet Hour, No Rush",
    "This Gentle Pause", "A Soft Light for Reading", "The Page That Waits", "A Quiet Room, One Verse",
    "Settling With the Word", "A Still Page Tonight", "The Unhurried Verse", "A Quiet Kind of Amen",
]
EN_DEVO_SCENES = [
    "a window seat at dawn", "a worn armchair", "a kitchen table before sunrise", "a quiet porch",
    "a study lamp's small circle of light", "a garden bench", "a quiet corner of a library",
    "a train seat by the window", "a bedside lamp", "a quiet hour before the house wakes",
    "a sunroom in early light", "a folding chair on the back step", "a blanket on the floor by the heater",
    "a window ledge above the street", "an empty church pew on a weekday", "a hammock under bare branches",
    "a stool by the coffee pot", "a windowsill full of plants", "a quiet booth in an empty café",
    "a rocking chair by the fire", "a desk facing an alley window", "a bench at the end of the dock",
    "a reading nook under the stairs", "a car parked with the engine off", "a porch step still cold with dew",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "a quiet nook by the radiator", "a window seat on a slow train", "a blanket fort of pillows", "a quiet spot under the stairs",
    "a porch swing at first light", "a quiet pew near the back", "a reading lamp by the bed", "a quiet corner of the kitchen",
    "a windowsill facing the garden", "a quiet bench under bare trees", "a chair pulled close to the fire",
    "a quiet loft above the street", "a folding stool by the window", "a quiet spot on the back steps",
    "a worn rug by the fireplace", "a quiet table by the window", "a hammock chair in the corner",
    "a quiet spot on the stairs", "a window seat above the garden", "a quiet nook in the attic",
    "a bench beneath a bare tree", "a quiet chair by the back door", "a windowsill facing the street",
    "a quiet spot in the greenhouse", "a low stool by the hearth",
]
EN_DEVO_REFRAIN_A = [
    "Still", "Slow", "Quiet", "Present", "Unhurried",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "Settled", "Patient", "Grounded", "Tender", "Content",
]
EN_DEVO_REFRAIN_B = ["Listening", "Waiting", "Watching", "Breathing", "Resting"]
EN_DEVO_V1_A = [
    "No rush to finish", "No need to hurry", "No rush to solve it",
    "No need to finish today", "No hurry to understand",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "No rush to answer it", "No need to explain it yet", "No rush to make it neat",
    "No need to have it settled", "No hurry to make sense of it",
]
EN_DEVO_V1_B = [
    "no rush to understand it all today", "just enough to sit with for now",
    "one line is enough for now", "today only needs this much", "this much is already enough",
]
EN_DEVO_V2_A = [
    "One line is enough to carry through the morning",
    "A single verse can hold the whole day steady",
    "Just one thought can carry the morning along",
    "A short line today is still enough light",
    "One quiet phrase can steady the whole day",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "A short phrase can still hold the whole day gently",
    "A single word today is already enough light",
    "One small line can carry the morning quietly",
    "A brief thought can steady the whole afternoon",
    "One quiet phrase can hold the evening still",
]
EN_DEVO_V2_B = [
    "Quiet holds more than it looks like — the reading settles in",
    "Stillness leaves room for the words to take root",
    "Silence has weight too — it's where the meaning gathers",
    "Quiet isn't absence, it's where attention finally lives",
    "Stillness is where a page gets to breathe",
]
EN_DEVO_OUTRO_TAIL = ["Amen, softly.", "Amen, unhurried.", "Amen, and rest.", "Amen, at last.", "Amen, gently."]
EN_DEVO_OPEN_A = [
    "and the page still open", "and the book still open", "and the light still low",
    "and the room still quiet", "and the morning still slow",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "and the candle still lit", "and the tea still warm", "and the hour still early",
    "and the house still asleep", "and the pages still open",
]
EN_DEVO_OPEN_B = ["today", "for now", "just now", "a little longer", "not far off"]


def _en_devo_lyrics(i: int, title: str, scene: str) -> str:
    v1 = f"{EN_DEVO_V1_A[i // 5]}, {EN_DEVO_V1_B[i % 5]}"
    # v2a/v2b were originally meant to each stand as their own full-length
    # sentence, but a 5-item pool indexed by i//5 (or i%5) alone repeats
    # every 5 songs when printed on its own line — so they're merged into
    # one line here (a genuine 5x5=25 divmod combo) instead of two lines.
    v2 = f"{EN_DEVO_V2_A[i // 5]}. {EN_DEVO_V2_B[i % 5]}"
    refrain = f"{EN_DEVO_REFRAIN_A[i // 5]}. {EN_DEVO_REFRAIN_B[i % 5]}. Enough."
    tail = EN_DEVO_OUTRO_TAIL[i % 5]
    opening = f"{EN_DEVO_OPEN_A[i // 5]}, {EN_DEVO_OPEN_B[i % 5]}"
    return (
        f"[Verse]\nJust {scene}, {opening}\n"
        f"{v1}\n\n"
        f"[Refrain]\n{title}\n{refrain}\n\n"
        f"[Verse]\n{v2}\n\n"
        f"[Outro]\n{title}. {tail}"
    )


def build_en_devotional(target: int = 25) -> dict:
    assert len(EN_DEVO_TITLES) >= target and len(EN_DEVO_SCENES) >= target
    variants = []
    for i in range(target):
        title = EN_DEVO_TITLES[i % len(EN_DEVO_TITLES)]
        scene = EN_DEVO_SCENES[i % len(EN_DEVO_SCENES)]
        bpm = 54 + (i * 2) % 13  # 54-66, between calm_piano (~54-66) and worship (66+)
        # 2026-09 expansion: freeze "unique piece N of <catalog_count>" at the
        # OLD catalog size (25) for already-downloaded indices (i < 25).
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"Quiet devotional companion piece, sparse vocal, near-instrumental with gentle "
            f"spoken-word-adjacent phrasing, scripture-reading companion mood, title theme: {title}, "
            f"scene: {scene}, minimal repetition, meditative unhurried pacing, soft piano and ambient "
            f"pad, breath-paced phrasing, whispered warmth, {bpm} BPM, no big chorus, no drums, "
            f"no belting, reflective quiet-room mood, original English"
        )
        style = (
            f"Devotional quiet-time companion music, sparse near-spoken vocal, minimal arrangement, "
            f"soft piano and ambient pad, {bpm} BPM, unhurried, meditative, sits between calm piano and "
            f"worship in intensity, unique piece {i+1} of {catalog_count}, no big chorus, no drums, no belting"
        )
        variants.append({
            "title": f"StateVerge Devotional EN — {title}",
            "prompt": prompt,
            "style": style,
            "lyrics": _en_devo_lyrics(i, title, scene),
        })
    base = variants[0]
    return {
        "category": "sv_devotional_en_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge Devotional — English",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 6. Mandarin devotional (灵修) — Zhang-Ziwei-adjacent, devotional-toned
# ─────────────────────────────────────────────────────────────────────────────
ZH_DEVO_TITLES = [
    "安静读经的时刻", "一页就好", "慢慢读", "清晨的一句话", "留白的时间",
    "不必都懂", "一句足够", "窗边的灵修", "微光读经", "安静十分钟",
    "一段就好", "灵修的呼吸", "低声的阿们", "书页间的安静", "早起读一句",
    "空白也是回应", "安静的边页", "读一句就够", "晨光里的停顿", "留一点安静",
    "灵修桌前", "一杯茶的时间", "慢下来读", "安静地记下", "读经后的沉默",
    # 2026-09 expansion (indices 25-49, appended only — do not reorder/edit above).
    "安静的这一页", "留白十分钟", "读经的呼吸", "一句就好安静", "慢慢合上书",
    "灯下读一句", "安静地翻页", "一段安静时光", "低声读经", "留一句给今天",
    "安静的窗边", "读一句就停", "灵修的午后", "安静的晨读", "一页的安静",
    "慢读的时光", "留白的清晨", "安静地停下", "读经前的静默", "一句话的重量",
    "安静地合上", "晨光读经", "留一点给自己", "安静读一段", "灵修的黄昏",
]
ZH_DEVO_P1_A = [
    "今天不多读", "今天只读一点", "今天不求多", "今天慢慢读", "今天少一点也好",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "今天不求懂透", "今天只读半句", "今天慢慢来", "今天不用赶", "今天留点空白",
]
ZH_DEVO_P1_B = ["只读懂这一句就好", "懂一句就已经足够", "读懂多少都可以", "这一句就是今天的全部", "读到这里就先停"]
ZH_DEVO_P1_C = [
    "安静不是没有话", "沉默不是没有话", "停顿不是没有话", "不说不是没有话", "慢也不是没有话",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "安静不是没有回应", "留白不是没有话", "沉默不是没有回应", "停下不是没有话", "慢读不是没有话",
]
ZH_DEVO_P1_D = ["是话都还没说完", "是话还留在心里", "是话想得更清楚一些", "是话在等一个时间", "是话还没到时候"]
ZH_DEVO_REF_A = [
    "静", "慢", "停", "柔", "轻",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "定", "安", "怀", "盼", "恒",
]
ZH_DEVO_REF_B = ["听", "候", "留", "念", "守"]
ZH_DEVO_P2_A = [
    "合上书页前", "放下笔之前", "离开书桌前", "吹熄灯之前", "起身之前",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "关灯之前", "离开之前", "睡前", "出门之前", "合眼之前",
]
ZH_DEVO_P2_B = ["留一点空白给自己", "留一句话给明天", "留一点安静给自己", "留一点余地给心里", "留一段时间给沉默"]
ZH_DEVO_P2_C = [
    "明天再继续", "下一次再说", "以后再慢慢懂", "改天再回来读", "日子还很长",
    # 2026-09 expansion (indices 25-49 use i//5 == 5..9 — appended only, do not reorder/edit above).
    "以后再读", "慢慢就懂了", "时间还很多", "以后会明白", "日子还长着",
]
ZH_DEVO_P2_D = ["今天先这样安静着", "今天先到这里就好", "今天先把心放下", "今天先不勉强自己", "今天先安静收尾"]
ZH_DEVO_TAIL = ["轻声地，阿们", "静静地，阿们", "慢慢地，阿们", "安静地，阿们", "柔声地，阿们"]


def _zh_devo_lyrics(i: int, title: str) -> str:
    p1a = f"{ZH_DEVO_P1_A[i // 5]}，{ZH_DEVO_P1_B[i % 5]}"
    p1b = f"{ZH_DEVO_P1_C[i // 5]}，{ZH_DEVO_P1_D[i % 5]}"
    ref = f"{ZH_DEVO_REF_A[i // 5]}。{ZH_DEVO_REF_B[i % 5]}。够了。"
    p2a = f"{ZH_DEVO_P2_A[i // 5]}，{ZH_DEVO_P2_B[i % 5]}"
    p2b = f"{ZH_DEVO_P2_C[i // 5]}，{ZH_DEVO_P2_D[i % 5]}"
    tail = ZH_DEVO_TAIL[i % 5]
    return (
        f"[段落]\n{p1a}\n{p1b}\n\n"
        f"[低吟]\n{title}\n{ref}\n\n"
        f"[段落]\n{p2a}\n{p2b}\n\n"
        f"[尾声]\n{title}，{tail}"
    )


def build_zh_devotional(target: int = 25) -> dict:
    assert len(ZH_DEVO_TITLES) >= target
    variants = []
    for i in range(target):
        title = ZH_DEVO_TITLES[i % len(ZH_DEVO_TITLES)]
        bpm = 52 + (i * 2) % 13  # 52-64
        # 2026-09 expansion: freeze "unique piece N of <catalog_count>" at the
        # OLD catalog size (25) for already-downloaded indices (i < 25).
        catalog_count = 25 if i < 25 else target
        prompt = (
            f"Mandarin devotional quiet-time companion piece titled {title}. Ziwei Zhang brand male "
            f"vocal, hushed and intimate, near-spoken delivery, devotional scripture-reading companion "
            f"mood, sparse piano, minimal arrangement, {bpm} BPM, breath-paced, whispered warmth, "
            f"not full song structure, meditative unhurried pacing, no big chorus, no drums, "
            f"natural fluent Mandarin, no political content, no aggressive tone"
        )
        style = (
            f"StateVerge Devotional, Mandarin, Ziwei Zhang brand hushed vocal, sparse piano, minimal "
            f"arrangement, {bpm} BPM, meditative, no big chorus, no drums, unique piece {i+1} of {catalog_count}"
        )
        variants.append({
            "title": title,
            "prompt": prompt,
            "style": style,
            "lyrics": _zh_devo_lyrics(i, title),
        })
    base = variants[0]
    return {
        "category": "zhangziwei_devotional_zh_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "张子维 · 灵修时刻",
        "artist": "张子维 Ziwei Zhang",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 7. Late-night gentle piano — instrumental sibling of sv_light_piano_instrumental
#    (that category reads bright / study-friendly / sunrise-adjacent, not night-specific)
# ─────────────────────────────────────────────────────────────────────────────
PIANO_NIGHT_TITLES = [
    "Moonlit Hush", "One Lamp Still On", "Half-Asleep Keys", "Quiet After Midnight", "Dim Window Nocturne",
    "Settling Into Sleep", "Low Light Lullaby Suite", "Late Hour, Soft Pedal", "Night Windowsill",
    "Last Light Out", "Slow Hours Piano", "Hushed Hallway Suite", "Night Rain on Keys",
    "Whispered Nocturne", "Between Midnight and Dawn", "Soft Dark Room", "Quiet House at 2am",
    "Unhurried Night Suite", "Dim Lamp Reverie", "Sleepy Sustain", "Night Window Reflection",
    "Half-Lit Piano Room", "Low Hum of Night", "Held Note, Held Breath", "Last Candle Nocturne",
    "Still House Suite", "Faint Streetlight Keys", "Slow Fade to Sleep", "Quiet Corner at Night",
    "Nightlight Nocturne", "Dark Room, Soft Keys", "The Last Waking Hour", "Gentle Nightfall Suite",
    "Sleepy Windowpane", "Midnight Stillness",
    # 2026-09 expansion (indices 35-69, appended only — do not reorder/edit above).
    "Midnight Sostenuto", "Low Lamp Reverie", "Quiet Hour Nocturne", "Dim Hallway Hush", "Soft Pedal Midnight",
    "Sleepless Keys Suite", "Night Window Hush", "One Candle Left", "Quiet Attic Nocturne", "Hushed Bedroom Suite",
    "Late Night Windowpane", "Dark House Lullaby", "Night Static Hush", "Slow Fade Nocturne", "Quiet Floorboards",
    "Half-Lit Nocturne", "Night Owl Piano", "Dim Corridor Suite", "Sleepy Streetlight Suite", "Last Lamp Nocturne",
    "Whispering Floorboards", "Quiet 3am Suite", "Night Fog Piano", "Faint Moonlight Keys", "Dark Windowsill Suite",
    "Held Sustain at Midnight", "Quiet Rainy Nocturne", "Hushed Hour Piano", "Low Candle Suite", "Sleepy Attic Keys",
    "Night Curtain Suite", "Softly Fading Nocturne", "Quiet House, Late", "Dim Room Sonata", "Last Light Nocturne",
]
# 35 individually distinct night-image phrases (direct index, size == target).
PIANO_NIGHT_IMAGES = [
    "a lamp still lit down the hall", "rain on a dark window", "a half-finished cup gone cold",
    "streetlight through thin curtains", "the last page of a book", "a clock too quiet to hear",
    "a door left open a crack", "the hum of a far-off train", "a blanket pulled up slow",
    "one star through the blinds", "a coat still hanging by the door", "the last light in a far window",
    "a kettle cooling on the stove", "a page marked and set aside", "the porch light left on for no one",
    "a radiator ticking as it cools", "a chair pushed back from the table", "the glow of a phone face-down",
    "a candle burned down to nothing", "frost forming at the window edge", "a floorboard that only creaks at night",
    "the last car passing on the street", "a photograph turned face to the wall", "a sweater left over a chair back",
    "the furnace clicking on and off", "a curtain moving with no wind", "a key left in an unlocked door",
    "a nightlight in an empty hallway", "the last dish left in the sink", "a window fogged from the cold outside",
    "a shadow the lamp can't quite reach", "the second hand slowing to a stop", "a hallway mirror catching no one",
    "a suitcase never quite unpacked", "the last ember settling in the grate",
    # 2026-09 expansion (indices 35-69, appended only — do not reorder/edit above).
    "a lampshade dimmed to amber", "the last light under a door", "a half-open window at night", "a phone charging in the dark",
    "the tick of a wall clock", "a single missed call notification", "the porch step gone cold", "a half-drawn curtain at midnight",
    "the last light down the street", "a glass of water by the bed", "the quiet hum of a fridge", "a coat draped over a chair",
    "the last bus passing empty", "a photo album left open", "the soft click of a door latch", "a candle guttering low",
    "the last light in a stairwell", "a window fogged with breath", "the quiet tick of a radiator", "a shadow crossing the ceiling",
    "the last glow of a screen", "a blanket half off the bed", "the quiet drip of a faucet", "a chair still warm from sitting",
    "the last leaf against the glass", "a night train far in the distance", "the quiet settle of old wood", "a single sock by the bed",
    "the last light in a neighbor's window", "a half-empty mug gone cold", "the quiet hush after a storm", "a moth against the window screen",
    "the last page left unread", "a hallway clock ticking softly", "the quiet stretch before sleep",
]

# Kept to <= 4 words each: at 5+ words, a phrase repeated across every column
# of its grid row (7 songs) would itself be a near-duplicate 6-word-overlap
# clause, even though the full combined line (with PIANO_SETTLE_B) is unique.
PIANO_SETTLE_A = [
    "the house settles", "the room stills", "the night lets go",
    "everything grows quiet", "the hour slows",
    # 2026-09 expansion (indices 35-69 use i//7 == 5..9 — appended only, do not reorder/edit above).
    "the dark leans in", "the silence deepens", "the night exhales",
    "the room lets go", "the hush settles in",
]

# Also kept short (<= 4 words) for the same reason as PIANO_SETTLE_A above —
# each of these 7 phrases repeats across 5 songs (one per PIANO_SETTLE_A row),
# so at 6+ words it would itself read as a shared near-duplicate clause.
PIANO_SETTLE_B = [
    "only the keys tonight", "only the notes now", "just the keys left",
    "only the piano now", "one more quiet breath", "only the notes here",
    "nothing more than keys",
]


def _piano_night_lyrics(i: int, title: str) -> str:
    # No vocals in this instrumental line — kept for catalog-validator parity with
    # sv_light_piano_instrumental (which carries the same optional field) and as a
    # mood/thumbnail note; ignored at submit time whenever no_vocals is true.
    image = PIANO_NIGHT_IMAGES[i]
    # a (5 items) and b (7 items) are only a genuine 5x7=35 divmod combo when
    # read together as ONE line — printed on separate lines they each repeat
    # on their own smaller period, so they're merged into a single line here.
    a = PIANO_SETTLE_A[i // 7]
    b = PIANO_SETTLE_B[i % 7]
    return f"{title} — instrumental, no vocals\n\n{image}, {a}, {b}"


def build_piano_late_night(target: int = 35) -> dict:
    assert len(PIANO_NIGHT_TITLES) >= target and len(PIANO_NIGHT_IMAGES) >= target
    assert len(PIANO_SETTLE_A) * len(PIANO_SETTLE_B) >= target
    variants = []
    for i in range(target):
        title = PIANO_NIGHT_TITLES[i % len(PIANO_NIGHT_TITLES)]
        bpm = 48 + (i * 2) % 15  # 48-62, slower/quieter than the 75 BPM daytime sibling
        key = ["C major", "G major", "D major", "A minor", "E minor", "F major"][i % 6]
        # 2026-09 expansion: freeze "unique track N of <catalog_count>" at the
        # OLD catalog size (35) for already-downloaded indices (i < 35).
        catalog_count = 35 if i < 35 else target
        prompt = (
            f"StateVerge Light original instrumental, no vocals, no covers, night and sleep friendly, "
            f"cinematic quality, title theme: {title}, moonlit hushed atmosphere, one lamp lit, "
            f"sustain pedal held long, sparse left hand, minimal note density, unhurried rubato, "
            f"{bpm} BPM, {key}, dim and settling, must sound clearly different from other tracks "
            f"in this album"
        )
        style = (
            f"Solo piano, dim and unhurried, late-night atmosphere, moonlit hush, warm reverb, sparse "
            f"left hand, minimal note density, unhurried rubato, sustain pedal held long, sleep and "
            f"late-night friendly, {bpm} BPM, {key}, unique track {i+1} of {catalog_count}, distinct melody "
            f"motif, no rap, no trap, no aggressive drums, no screaming vocals, no heavy metal, "
            f"no distorted guitars, no EDM drops, no harsh sounds, no dark horror atmosphere, "
            f"no jarring dynamics, keep dim, keep settled, keep gentle"
        )
        variants.append({
            "title": f"Late Night Piano Instrumental — {title}",
            "prompt": prompt,
            "style": style,
            "lyrics": _piano_night_lyrics(i, title),
        })
    base = variants[0]
    return {
        "category": "sv_light_piano_late_night_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "Late Night Piano Instrumental",
        "no_vocals": True,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 8. English dark cathartic anthemic pop — "inner scream / release" theme
#    (2026-09 new brief: 内心呐喊 / 释放压力情绪 — raw powerful belting vocals,
#    hushed near-whisper verse swelling into an explosive wordless ad-lib
#    chorus, cathartic release arc, dark anthemic minor-key pop, cinematic
#    build. This is a fresh, distinct secular-emotional lane — NOT a reuse of
#    any worship/devotional vocabulary above, and NOT a description of any
#    real performer's voice or style: every prompt/style string below is
#    built from concrete production/vocal descriptors only (see
#    POLLUTION_GUARD_RELEASE_EN) — no artist names, no "in the style of"
#    phrasing, no cover framing, matching this repo's standing Suno brand
#    rule (Suno blocks artist-name/style-of prompts; see
#    scripts/suno/diversify_suno_prompts.py's "NO artist names" convention).
# ─────────────────────────────────────────────────────────────────────────────
POLLUTION_GUARD_RELEASE_EN = (
    "No rap, no trap, no EDM drops, no harsh screamo growl vocals, no distorted guitars, "
    "no explicit lyrics, no self-harm content, no despair without release, no real artist "
    "names, no impersonation of any performer, no 'in the style of' phrasing, no cover "
    "version, keep the arc cathartic and redemptive — release, not rage"
)

RELEASE_EN_TITLES = [
    "Breaking the Surface", "Finally Exhale", "Walls Coming Down", "Let It Out Tonight",
    "Holding My Breath No More", "Cracking Open", "Weight Off My Chest", "Louder Than Silence",
    "The Scream I Never Said", "Quiet Storm Inside", "Coming Undone Loud", "Chest Wide Open",
    "Static in My Ribs", "The Pressure Finally Breaks", "Unclenched", "After the Flood",
    "Every Held-In Year", "The Long Exhale", "Wide Open Wound", "Falling Open",
    "Undertow of Everything", "The Ceiling Finally Cracked", "What I Never Screamed", "Break Like Weather",
    "Storm I Kept Inside", "The Room Where I Let Go", "Every Locked Door in Me", "The Night I Stopped Holding On",
    "Shatterproof No More", "Bursting at the Seams", "The Flood I Swallowed", "Unsaid and Unbroken",
    "Cracked Ribs, Clear Sky", "The Weight I Finally Dropped", "Wildfire Under My Skin", "The Break Before the Calm",
    "Everything I Bit Back", "The Wall Finally Gave", "After Years of Quiet", "The Scream That Became a Song",
    "Undone in the Open", "Every Breath I Rationed", "The Pressure Valve", "Coming Up for Air",
    "The Year I Stopped Bracing", "Loud Enough to Let Go", "The Fault Line in My Chest", "Everything I Carried Alone",
    "The Night the Walls Fell", "Finally, the Exhale",
]
RELEASE_EN_SCENES = [
    "empty stairwell at 2am", "car parked with the windows fogged", "shower running long after the water's cold",
    "rooftop edge in the wind", "elevator alone going nowhere", "hallway mirror at midnight",
    "steering wheel gripped white-knuckled", "pillow pressed hard against my mouth", "empty gym after closing",
    "phone screen dimmed to black", "bathroom floor, door locked", "parking garage, engine still running",
    "hotel room with the curtains drawn", "back stairwell during the fire drill", "empty subway car past midnight",
    "closet with the door pulled shut", "highway shoulder, hazards blinking", "rooftop at the end of a long shift",
    "locker room after everyone's gone", "kitchen floor at 3am", "car in the driveway, keys still in hand",
    "stairwell landing between two floors", "empty office after the lights go out", "balcony railing in the cold",
    "bathtub with the water gone still", "waiting room chair, hands in fists", "attic crawlspace, dust in the light",
    "back porch steps in the dark", "elevator stuck between floors", "empty pool deck after hours",
    "car wash bay, engine off", "hospital hallway at 4am", "school hallway after the bell",
    "rooftop parking lot, city below", "basement stairs, one bulb lit", "train platform, last train gone",
    "changing room, mirror fogged", "empty church pew on a weekday", "laundromat at closing time",
    "fire escape above the alley", "empty bleachers after the game", "hallway closet, coats still hung",
    "parking lot under a flickering light", "back seat, city lights blurring past", "rooftop stairwell door propped open",
    "empty diner booth past midnight", "bridge overlook, wind picking up", "garage with the door pulled down",
    "hallway outside a closed door", "empty field past the streetlights",
]
RELEASE_EN_VOCAL = [
    "raw powerful belting female vocal, hushed near-whisper verse breaking into explosive wordless ad-libs",
    "raw powerful belting male vocal, restrained verse igniting into a soaring wordless release",
    "raw powerful belting alto vocal, held-breath verse cracking wide open into a cathartic wordless chorus",
    "raw powerful belting tenor vocal, whispered verse surging into an explosive wordless peak",
    "raw powerful belting mezzo-soprano vocal, trembling near-whisper verse breaking open into wordless ad-libs",
    "raw powerful belting vocal, bottled-up verse detonating into a wordless cathartic peak",
]
RELEASE_EN_KEYS = ["D minor", "A minor", "E minor", "G minor", "C minor", "B minor"]

# Direct-indexed banks (size == 50 == target): each index i maps 1:1 to a
# distinct value, and h2/v2/p2 draw from the SAME bank at a fixed offset
# (mod 50) — a bijective cyclic shift, same anti-collision technique used by
# EN_STOCK_HOPE/VERB/PLACE and GOTH_EN_VIRTUE/VERB above.
RELEASE_EN_STATE = [
    "Tight", "Held", "Clenched", "Bottled", "Braced", "Guarded", "Silent", "Strained", "Locked", "Weighted",
    "Numb", "Rigid", "Wound", "Careful", "Contained", "Restrained", "Coiled", "Sealed", "Hardened", "Shielded",
    "Open", "Loose", "Free", "Light", "Clear", "Released", "Unbound", "Weightless", "Breathing", "Rising",
    "Softened", "Unclenched", "Steady", "Whole", "Bare", "Bright", "Calm", "Easy", "Untangled", "Unraveled",
    "Loud", "Alive", "Wide", "Awake", "Honest", "Bold", "Brave", "True", "Warm", "Vast",
]
RELEASE_EN_VERB = [
    "holds its breath", "grips the wheel", "swallows the sound", "clenches every muscle", "counts the exits",
    "bites back the words", "keeps the door locked", "braces for the fall", "holds the line quiet", "waits for the crack",
    "keeps it all inside", "presses down harder", "holds the weight alone", "keeps the walls up", "grits through the silence",
    "holds on white-knuckled", "keeps the static low", "waits out the pressure", "keeps the scream contained", "holds the flood back",
    "finally breaks the surface", "lets the walls come down", "opens like a fault line", "breathes for the first time", "lets go of the weight",
    "comes undone soft", "cracks wide open", "spills out into the light", "unclenches every fist", "breathes out the static",
    "lets the pressure go", "opens the locked door", "drops the weight at last", "breaks into the open", "rises out of the flood",
    "lets the scream become song", "finds the exit at last", "breathes into the wide open", "lets the storm pass through", "opens every closed door",
    "stops counting the exits", "lets the static clear", "breaks the held-in silence", "finally lets the walls fall", "comes up for air at last",
    "lets the fault line open", "breathes out years of held breath", "finally sets the weight down", "lets the flood finally rise", "opens into the wide sky",
]
RELEASE_EN_PLACE = [
    "my chest", "my throat", "my ribs", "these walls", "the silence",
    "my shoulders", "the static", "my clenched jaw", "the locked door", "my held breath",
    "the stairwell", "the quiet room", "the empty hallway", "the parked car", "the bathroom floor",
    "the rooftop edge", "the fogged mirror", "the closed door", "the dark closet", "the flickering light",
    "the wide open sky", "the open window", "the morning light", "the empty field", "the clear horizon",
    "the open road", "the quiet street", "the calm water", "the open door", "the bright room",
    "my open hands", "my steady breath", "my loosened grip", "my softened voice", "my open chest",
    "the wide-open floor", "the still water", "the clear sky", "the open field", "the calm shore",
    "the room I finally left", "the door I finally opened", "the weight I finally dropped", "the flood I finally let rise", "the silence I finally broke",
    "the wall I finally brought down", "the breath I finally took", "the scream I finally let out", "the storm I finally survived", "the light I finally found",
]
# 10x5 divmod-combined banks: pool_a[i//5] + pool_b[i%5] gives 50 unique
# lines even though only 15 short phrases were authored per line.
RELEASE_EN_PRECHORUS_A = [
    "I've held this in for years", "I've carried this too long", "I've kept this locked up tight",
    "I've swallowed this too long", "I've braced for this too long", "I've counted every exit",
    "I've bitten back the words", "I've kept the walls up long enough", "I've held my breath too long",
    "I've carried this alone too long",
]
RELEASE_EN_PRECHORUS_B = [
    "but not tonight", "but not anymore", "but I can't hold it now", "but I won't hold it back", "but I'm done holding on",
]
RELEASE_EN_BRIDGE_A = [
    "Maybe breaking isn't losing", "Maybe falling apart is healing", "Maybe the scream is the prayer",
    "Maybe letting go is winning", "Maybe the cracking is the cure", "Maybe the flood is the mercy",
    "Maybe the break is the beginning", "Maybe the fall is the landing", "Maybe undone is unburdened",
    "Maybe the storm is the relief",
]
RELEASE_EN_BRIDGE_B = [
    "so let it break", "so let it fall", "so let it go", "so let it rise", "so let it out",
]
RELEASE_EN_V2_A = [
    "No more counting the exits", "No more holding the static", "No more bracing for the fall",
    "No more swallowing the sound", "No more carrying it silent", "No more gripping the wheel",
    "No more biting back the words", "No more keeping the walls up", "No more holding my breath",
    "No more carrying it alone",
]
RELEASE_EN_V2_B = [
    "just this breaking open", "just this letting go", "just this coming undone", "just this breathing free", "just this wide-open sky",
]
# Wordless ad-lib flavor ("aaah"/"oh") lives here, combined per song, so it
# never repeats as a static identical line across all 50 songs.
RELEASE_EN_CHORUS_TAIL_A = [
    "and the aaah breaks loud", "and the oh rises high", "and the wordless cry lifts",
    "and the ad-lib breaks free", "and the held note finally cracks", "and the wordless wail rises",
    "and the aaah finally lands", "and the oh finally breaks", "and the cry finally lifts",
    "and the wordless note breaks open",
]
RELEASE_EN_CHORUS_TAIL_B = ["tonight", "at last", "right now", "for good", "once more"]
RELEASE_EN_OUTRO_A = [
    "still shaking, still standing", "still trembling, still whole", "still breaking, still here",
    "still open, still breathing", "still raw, still alive", "still cracked, still clear",
    "still loud, still free", "still bare, still steady", "still undone, still okay",
    "still wide open, still whole",
]
RELEASE_EN_OUTRO_B = ["after everything", "after all that weight", "after the flood", "after the silence", "after the storm"]


def _en_release_lyrics(i: int, title: str, scene: str) -> str:
    h1 = RELEASE_EN_STATE[i]
    h2 = RELEASE_EN_STATE[(i + 25) % 50]
    v1 = RELEASE_EN_VERB[i]
    v2 = RELEASE_EN_VERB[(i + 19) % 50]
    p1 = RELEASE_EN_PLACE[i]
    p2 = RELEASE_EN_PLACE[(i + 13) % 50]
    pre = f"{RELEASE_EN_PRECHORUS_A[i // 5]}, {RELEASE_EN_PRECHORUS_B[i % 5]}"
    bridge1 = f"{RELEASE_EN_BRIDGE_A[i // 5]}, {RELEASE_EN_BRIDGE_B[i % 5]}"
    v2lead = f"{RELEASE_EN_V2_A[i // 5]} {RELEASE_EN_V2_B[i % 5]}"
    chorus_tail = f"{RELEASE_EN_CHORUS_TAIL_A[i // 5]} {RELEASE_EN_CHORUS_TAIL_B[i % 5]}"
    outro = f"{RELEASE_EN_OUTRO_A[i // 5]}, {RELEASE_EN_OUTRO_B[i % 5]}"
    return (
        f"[Verse 1]\n{scene}, {h1.lower()} and holding still\n"
        f"{h1} in {p1}, it {v1}\n\n"
        f"[Pre-Chorus]\n{pre}\n\n"
        f"[Chorus]\n{h1} in {p1}, it {v1}\n"
        f"{h2} in {p2}, it {v2}\n"
        f"{title}, {chorus_tail}\n\n"
        f"[Verse 2]\n{v2lead}\n"
        f"{scene}, {h2.lower()} at last\n\n"
        f"[Bridge]\n{bridge1}\n"
        f"{h1.lower()} isn't the end, it's the opening\n\n"
        f"[Final Chorus]\n{h1} in {p1}, it {v1}\n"
        f"{h2} in {p2}, it {v2}\n\n"
        f"[Outro]\n{title}, {outro}"
    )


def build_en_release(target: int = 50) -> dict:
    assert len(RELEASE_EN_TITLES) >= target and len(RELEASE_EN_SCENES) >= target
    assert len(RELEASE_EN_STATE) >= target and len(RELEASE_EN_VERB) >= target
    assert len(RELEASE_EN_PLACE) >= target
    variants = []
    for i in range(target):
        title = RELEASE_EN_TITLES[i % len(RELEASE_EN_TITLES)]
        scene = RELEASE_EN_SCENES[i % len(RELEASE_EN_SCENES)]
        vocal = RELEASE_EN_VOCAL[i % len(RELEASE_EN_VOCAL)]
        key = RELEASE_EN_KEYS[i % len(RELEASE_EN_KEYS)]
        bpm = 66 + (i * 3) % 40  # 66-105, hushed verse building into an explosive anthemic chorus
        prompt = (
            f"StateVerge Release original song, no covers, radio quality, dark cathartic anthemic pop, "
            f"{vocal}, title theme: {title}, scene: {scene}, big dynamic swell from a hushed "
            f"near-whisper verse into an explosive chorus, cathartic release arc (holding it in, then "
            f"breaking open), cinematic build, wordless \"aaah\"/\"oh\"-style ad-lib vocalizations at "
            f"the emotional peak, inner-pressure and finally-letting-go imagery, {key}, {bpm} BPM, "
            f"original English lyrics, clearly different melody and arrangement from other songs, "
            f"no real artist references, no cover version"
        )
        style = (
            f"Dark cathartic anthemic pop, {vocal}, hushed-verse-to-explosive-chorus dynamic swell, "
            f"cathartic release arc, cinematic build, scene: {scene}, {key}, {bpm} BPM, unique song "
            f"{i+1} of {target}, distinct hook melody, {POLLUTION_GUARD_RELEASE_EN}"
        )
        variants.append({
            "title": f"StateVerge Release EN — {title}",
            "prompt": prompt,
            "style": style,
            "lyrics": _en_release_lyrics(i, title, scene),
        })
    base = variants[0]
    return {
        "category": "sv_release_en_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge Release — English Inner Scream Pop",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 9. Mandarin dark cathartic anthemic pop — same 内心呐喊/释放压力情绪 theme.
#
#    NOTE on category naming/branding: this is deliberately NOT prefixed
#    "zhangziwei_" and carries no "artist" field, matching the precedent set
#    by sv_worship_zh_v1 above (an unbranded StateVerge Mandarin sub-line)
#    rather than the "zhangziwei_" persona lines (stock/devotional). Per
#    docs/stateverge_music/chinese_song_core_rules.md, the Zhang Ziwei brand
#    voice is explicitly documented as restrained/克制 with "禁止：尖锐喊唱，
#    夸张转音，炫技高音" (no sharp screaming, no exaggerated runs, no vocal
#    showoff) — directly at odds with this brief's raw-powerful-belting /
#    explosive-wordless-ad-lib ask. Rather than stretch the persona's
#    documented voice past its own rule (or silently violate it), this
#    category is built the same way sv_worship_zh_v1 already handled an
#    identical tension (that category pushed intensity beyond the documented
#    gentle-worship baseline and also dropped the zhangziwei_ prefix/artist
#    field for the same reason). It still draws on the brand's core Mandarin
#    vocabulary and imagery conventions from that doc (city/night/light
#    imagery blended with the new stress/release imagery, piano + acoustic
#    guitar + real drums + strings instrumentation, simple/natural spoken-
#    register Mandarin, none of the doc's 禁用词 list, and 释怀-style
#    catharsis rather than 愤怒/仇恨/抱怨 per the doc's 情绪方向 guidance) so it
#    still reads as part of the same StateVerge Mandarin universe.
# ─────────────────────────────────────────────────────────────────────────────
RELEASE_ZH_TITLES = [
    "终于呼吸", "卸下重量", "松开拳头", "浪潮退了", "墙终于倒下",
    "深呼吸之后", "说出那句话", "潮水退去的夜晚", "松开的那一刻", "压在心口的石头",
    "终于哭出声", "黑夜里的呐喊", "胸口松开了", "那口终于呼出的气", "崩塌之后的安静",
    "拳头松开的夜晚", "藏了很久的那句话", "浪退了心就静了", "呐喊之后是安静", "卸下的那一晚",
    "终于说给自己听", "压抑之后的释放", "心口的石头落地", "那道墙塌了", "深夜的一声呐喊",
    "松绑", "潮水终于退了", "呼吸重新开始", "那口气终于呼出", "紧绷之后的松开",
    "说不出口的终于说了", "黑夜接住了呐喊", "卸下所有重量", "松开手也松开心", "终于不再硬撑",
    "浪潮之后的平静", "崩溃也是一种释放", "那一晚终于哭了", "压力退潮的夜晚", "松开的呼吸",
    "心里的墙倒了", "终于卸下伪装", "呐喊之后的光", "松开紧握的手", "那声终于喊出的呐喊",
    "卸下心里的石头", "深夜终于崩溃", "潮水退去 心事落地", "松开的那口气", "终于把话说出口",
]
RELEASE_ZH_IMAGES = [
    "胸口", "呼吸", "拳头", "喉咙", "肩膀", "心跳", "沉默", "浪潮", "潮水", "深夜",
    "黑夜", "墙", "石头", "重量", "呐喊", "泪水", "静默", "风声", "浪花", "海浪",
    "车窗", "路灯", "天台", "楼梯间", "电梯", "镜子", "浴室", "深巷", "末班车", "月台",
    "晨光", "日出", "清风", "空气", "呼吸声", "心口", "双手", "肩上的担子", "紧握的手", "松开的手",
    "风", "潮汐", "天空", "云层", "海边", "长堤", "浪尖", "夜风", "星光", "黎明",
]
RELEASE_ZH_V1B_A = [
    "我把呼吸压低", "我把拳头握紧", "我把声音吞下", "我把肩膀绷紧", "我把眼泪憋住",
    "我把话咽回去", "我把力气握紧", "我把情绪按住", "我把心事锁住", "我把呼吸放轻",
]
RELEASE_ZH_V1B_B = ["怕说出口就再也收不回", "怕被人看见我的脆弱", "怕一开口就崩溃", "怕这份重量被人发现", "怕这份委屈被人看穿"]
RELEASE_ZH_PRE_A = [
    "不需要完美的坚强", "不需要说得清楚", "不需要止住的眼泪", "不需要憋住的呼吸", "不需要装作没事",
    "不需要绷紧的肩膀", "不需要藏起的伤口", "不需要收好的情绪", "不需要压住的呐喊", "不需要假装平静",
]
RELEASE_ZH_PRE_B = ["只要这一声不再压抑的呼吸", "只要这一次敢哭出来的勇气", "只要这一句终于说出的话", "只要这一次松开的拳头", "只要这一刻不再硬撑"]
RELEASE_ZH_V2_A = [
    "不是每一次都撑得住", "不是每一次都能忍住", "不是每一次都不崩溃", "不是每一次都装得下去", "不是每一次都咽得下",
    "不是每一次都不动摇", "不是每一次都能微笑", "不是每一次都能松开", "不是每一次都能呼吸", "不是每一次都能坚强",
]
RELEASE_ZH_V2_B = ["为什么这份重量这样沉", "为什么这口气这样紧", "为什么这份压力这样满", "为什么这份沉默这样重", "为什么这份呐喊这样久"]
RELEASE_ZH_BRIDGE1_A = [
    "不装", "不忍", "不憋", "不锁", "不藏",
    "不压", "不硬撑", "不再假装", "不再收着", "不再绷紧",
]
RELEASE_ZH_BRIDGE1_B = ["不再假装没事", "不再一个人扛", "不再咽回眼泪", "不再压住声音", "不再收起脆弱"]
RELEASE_ZH_BRIDGE2_A = [
    "崩溃也是一种", "眼泪也是一种", "呐喊也是一种", "松开也是一种", "沉默也是一种",
    "颤抖也是一种", "脆弱也是一种", "卸下也是一种", "放手也是一种", "喘息也是一种",
]
RELEASE_ZH_BRIDGE2_B = ["被自己接住的方式", "被这座城市接住的方式", "被夜色接住的方式", "被风声接住的方式", "被时间接住的方式"]
RELEASE_ZH_CHORUS_TAIL_A = [
    "就算胸口还很紧", "就算呼吸还没顺", "就算拳头还没松", "就算浪潮还没退", "就算重量还没卸下",
    "就算眼泪还没干", "就算沉默还没破", "就算黑夜还没退去", "就算呐喊还没出口", "就算伤口还没愈合",
]
RELEASE_ZH_CHORUS_TAIL_B = ["呼吸已经先松开", "自由已经先到", "光已经先照进来", "释放已经在路上", "平静已经先来"]


def _zh_release_lyrics(i: int, title: str) -> str:
    img1 = RELEASE_ZH_IMAGES[i]
    # Bijective cyclic-shift offset (mod 50) — same anti-collision technique
    # as _zh_gothic_worship_lyrics()'s img2 above, sized for this category's
    # 50-item bank instead of that category's 25-item one.
    img2 = RELEASE_ZH_IMAGES[(i + 11) % 50]
    v1b = f"{RELEASE_ZH_V1B_A[i // 5]}，{RELEASE_ZH_V1B_B[i % 5]}"
    pre = f"{RELEASE_ZH_PRE_A[i // 5]}，{RELEASE_ZH_PRE_B[i % 5]}"
    v2 = f"{RELEASE_ZH_V2_A[i // 5]}，{RELEASE_ZH_V2_B[i % 5]}"
    bridge1 = f"{RELEASE_ZH_BRIDGE1_A[i // 5]}，{RELEASE_ZH_BRIDGE1_B[i % 5]}"
    bridge2 = f"{RELEASE_ZH_BRIDGE2_A[i // 5]}，{RELEASE_ZH_BRIDGE2_B[i % 5]}"
    chorus_tail = f"{RELEASE_ZH_CHORUS_TAIL_A[i // 5]}，{RELEASE_ZH_CHORUS_TAIL_B[i % 5]}"
    return (
        f"[Verse 1]\n{img1}压在心口，肩膀却先松了下来\n"
        f"{v1b}\n\n"
        f"[Pre-Chorus]\n{pre}\n\n"
        f"[Chorus]\n{title}，我不再压抑\n"
        f"{img2}都记得，我曾经憋着这口气\n"
        f"{chorus_tail}\n\n"
        f"[Verse 2]\n{v2}\n"
        f"但{img1}教会我，释放比沉默更轻\n\n"
        f"[Bridge]\n{bridge1}\n"
        f"{bridge2}\n\n"
        f"[Final Chorus]\n{title}，我不再压抑\n"
        f"{img2}都记得，我曾经憋着这口气\n\n"
        f"[Outro]\n{img1}松开了，呼吸也松开了"
    )


def build_zh_release(target: int = 50) -> dict:
    assert len(RELEASE_ZH_TITLES) >= target and len(RELEASE_ZH_IMAGES) >= target
    variants = []
    for i in range(target):
        title = RELEASE_ZH_TITLES[i % len(RELEASE_ZH_TITLES)]
        img = RELEASE_ZH_IMAGES[i % len(RELEASE_ZH_IMAGES)]
        bpm = 64 + (i * 3) % 38  # 64-101, hushed verse building into an explosive anthemic chorus
        prompt = (
            f"Mandarin dark cathartic anthemic pop song titled {title}. raw powerful belting Mandarin "
            f"vocal, hushed near-whisper verse swelling into an explosive wordless ad-lib chorus, "
            f"cathartic release arc, holding it in then breaking open, wordless \"aaah\"/\"oh\"-style "
            f"vocalizations at the emotional peak, piano and acoustic guitar building into real drum "
            f"kit and strings, central image: {img}, cinematic build, minor key, gentle-to-soaring "
            f"emotional build, {bpm} BPM, natural fluent Mandarin, memorable cathartic chorus hook, "
            f"professional radio quality, no political content, no real artist references, no "
            f"'in the style of' phrasing, no cover version, unique melody and lyrics only"
        )
        style = (
            f"StateVerge Release, Mandarin vocal, dark cathartic anthemic pop, raw powerful belting "
            f"vocal, hushed-verse-to-explosive-chorus dynamic swell, wordless ad-lib peak, piano and "
            f"acoustic guitar building to real drums and strings, minor key, {bpm} BPM, professional "
            f"production, unique song {i+1} of {target}, no real artist references, no cover version"
        )
        variants.append({
            "title": title,
            "prompt": prompt,
            "style": style,
            "lyrics": _zh_release_lyrics(i, title),
        })
    base = variants[0]
    return {
        "category": "sv_release_zh_v1",
        "style": base["style"],
        "prompt": base["prompt"],
        "title": "StateVerge 情绪释放 · 华语",
        "no_vocals": False,
        "target": target,
        "prompt_variants": variants,
        **COMMON_DEFAULTS,
    }


def main() -> None:
    catalog = [
        build_en_stock_general(50),
        build_zh_stock_general(50),
        build_en_worship(50),
        build_zh_worship(50),
        build_en_devotional(50),
        build_zh_devotional(50),
        build_piano_late_night(70),
        build_en_release(50),
        build_zh_release(50),
    ]

    errors = validate_catalog(catalog)
    dup_lines = find_duplicate_lines(catalog)
    dup_titles = _find_duplicate_titles(catalog)
    gothic_overlap = _check_gothic_supplement_overlap(catalog)
    if errors or dup_lines or dup_titles or gothic_overlap:
        for e in errors:
            print("VALIDATION ERROR:", e)
        for line, titles in dup_lines.items():
            print(f"DUPLICATE LINE across {titles}: {line!r}")
        for t, cats in dup_titles.items():
            print(f"DUPLICATE TITLE across {cats}: {t!r}")
        for e in gothic_overlap:
            print("GOTHIC SUPPLEMENT OVERLAP:", e)
        raise SystemExit(1)

    OUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total_variants = sum(len(e["prompt_variants"]) for e in catalog)
    print(f"Wrote {OUT} — {len(catalog)} categories, {total_variants} prompt_variants total")
    print("Strict dedup check: 0 duplicate lines, 0 duplicate titles, 0 validate_catalog errors.")
    print("Gothic supplement cross-file overlap check: 0 conflicts (categories 3 & 4 vs "
          "stateverge_gothic_worship_supplement_catalog.json + gothic_worship_themes.py).")
    for e in catalog:
        print(f"  {e['category']:<30} target={e['target']:>3}  variants={len(e['prompt_variants'])}  "
              f"chunk_size={e['chunk_size']}  batch_delay={e['batch_delay']}")


def _find_duplicate_titles(catalog: list[dict]) -> dict[str, list[str]]:
    """Flag any title string reused anywhere in the catalog (even within one category)."""
    seen: dict[str, list[str]] = {}
    for entry in catalog:
        cat = entry["category"]
        for v in entry.get("prompt_variants") or []:
            t = str(v.get("title") or "").strip().lower()
            if not t:
                continue
            seen.setdefault(t, []).append(cat)
    return {t: cats for t, cats in seen.items() if len(cats) > 1}


def _load_gothic_supplement_texts() -> tuple[set[str], set[str]]:
    """Read-only load of the repo's SEPARATE, already-mature gothic worship
    pipeline (stateverge_gothic_worship_supplement_catalog.json, an
    8-base-song/400-target catalog, plus its gothic_worship_themes.py theme
    source) — used ONLY to check the new categories 3/4 dark-gothic rewrite
    below for overlap. Never writes to or regenerates either file."""
    supplement_path = SCRIPT_DIR / "stateverge_gothic_worship_supplement_catalog.json"
    titles: set[str] = set()
    texts: set[str] = set()
    if supplement_path.exists():
        data = json.loads(supplement_path.read_text(encoding="utf-8"))
        for entry in data:
            for key in ("prompt", "style", "title"):
                if entry.get(key):
                    texts.add(str(entry[key]))
            for v in entry.get("prompt_variants") or []:
                if not isinstance(v, dict):
                    continue
                t = str(v.get("title") or "").split(" · ")[0].strip()
                if t:
                    titles.add(t.lower())
                for key in ("prompt", "style", "lyrics"):
                    if v.get(key):
                        texts.add(str(v[key]))
    try:
        from gothic_worship_themes import SONGS
        for title, _emotion, style_prompt, lyric_seed_lines in SONGS:
            titles.add(title.split(" (")[0].strip().lower())
            texts.add(style_prompt)
            texts.update(lyric_seed_lines)
    except Exception as e:
        print(f"WARNING: could not load gothic_worship_themes.py for overlap check: {e}")
    return titles, texts


def _check_gothic_supplement_overlap(catalog: list[dict]) -> list[str]:
    """Cross-file check (2026-09 brief correction): categories
    sv_worship_en_stock_v1 / sv_worship_zh_v1 were just rewritten as dark
    gothic Christian worship. Confirm the new titles/lyric lines/chorus
    hooks do NOT duplicate or closely resemble (6+ shared words) anything in
    the repo's separate gothic worship pipeline
    (stateverge_gothic_worship_supplement_catalog.json /
    gothic_worship_themes.py)."""
    supplement_titles, supplement_texts = _load_gothic_supplement_texts()
    errors: list[str] = []
    target_cats = {"sv_worship_en_stock_v1", "sv_worship_zh_v1", "sv_release_en_v1"}
    for entry in catalog:
        if entry.get("category") not in target_cats:
            continue
        for v in entry.get("prompt_variants") or []:
            title = str(v.get("title") or "").strip()
            base_title = title.split(" — ")[-1].strip()
            if title.lower() in supplement_titles or base_title.lower() in supplement_titles:
                errors.append(f"{entry['category']}: title {title!r} duplicates gothic supplement catalog")
            lyrics = str(v.get("lyrics") or "")
            for raw_line in lyrics.splitlines():
                line = raw_line.strip()
                if not line or line.startswith("["):
                    continue
                for text in supplement_texts:
                    if overlap_too_high(line, text, min_words=6):
                        errors.append(
                            f"{entry['category']}/{title}: line {line!r} overlaps gothic supplement "
                            f"content (6+ word match)"
                        )
                        break
    return errors


if __name__ == "__main__":
    main()
