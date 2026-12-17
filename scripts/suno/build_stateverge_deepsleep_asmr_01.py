#!/usr/bin/env python3
"""Build StateVerge Deep Focus channel — deep sleep / ASMR instrumental catalog, part 1 of 2.

100 total instrumental (no_vocals) tracks across 10 categories, 50 per file.
No lyrics needed -- pure ambient/instrumental for background use under sleep
shorts. Pair with the separate emotional-copy caption library for on-screen
text (decoupled: any caption line works with any track).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_deepsleep_asmr_catalog_01.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

# (title, scene_id, category, style_string)
TRACKS: list[tuple[str, str, str, str]] = [
    # ── 雨夜助眠 rainy night (10) ──────────────────────────────────────────
    ("雨落窗台", "rain_on_windowsill", "rainy_night", "Ambient instrumental, soft rain texture layered under slow warm pad, distant thunder rumble, no percussion, BPM: 50, Key: A Minor"),
    ("屋檐雨声", "eave_rain", "rainy_night", "Ambient instrumental, gentle rain on rooftop texture, warm felt piano notes sparse and slow, deep reverb tail, BPM: 48, Key: D Minor"),
    ("深夜细雨", "midnight_drizzle", "rainy_night", "Ambient instrumental, light drizzle texture, soft synth drone underneath, minimal movement, BPM: 45, Key: E Minor"),
    ("雨中森林", "rain_in_forest", "rainy_night", "Ambient instrumental, rain mixed with distant forest ambience, soft string pad, slow swelling texture, BPM: 50, Key: G Minor"),
    ("雷雨夜曲", "thunderstorm_night", "rainy_night", "Ambient instrumental, gentle thunderstorm texture, low warm drone, occasional soft piano chord, BPM: 46, Key: C Minor"),
    ("雨伞下的宁静", "under_the_umbrella", "rainy_night", "Ambient instrumental, close-mic rain texture, soft ambient pad, slow fade dynamics, BPM: 52, Key: A Major", ),
    ("窗外的雨季", "rainy_season_outside", "rainy_night", "Ambient instrumental, sustained rain wash, warm analog pad, very slow harmonic movement, BPM: 44, Key: F Minor"),
    ("湖畔夜雨", "lakeside_night_rain", "rainy_night", "Ambient instrumental, soft rain over water ripple texture, gentle warm pad, BPM: 48, Key: D Major"),
    ("雨声与月光", "rain_and_moonlight", "rainy_night", "Ambient instrumental, delicate rain texture, ethereal shimmering pad, sparse celesta touches, BPM: 50, Key: B Minor"),
    ("温柔雷声", "gentle_thunder", "rainy_night", "Ambient instrumental, distant soft thunder texture under warm drone, no sudden dynamics, BPM: 46, Key: E Major"),

    # ── 森林呼吸 forest breathing (10) ─────────────────────────────────────
    ("松林晨雾", "pine_forest_mist", "forest_breath", "Ambient instrumental, soft forest ambience with distant birdsong, warm string pad, unhurried breathing-paced swells, BPM: 55, Key: G Major"),
    ("竹林清风", "bamboo_forest_breeze", "forest_breath", "Ambient instrumental, gentle wind-through-leaves texture, soft flute-like pad tones, sparse and airy, BPM: 58, Key: A Major"),
    ("溪流森林", "forest_stream", "forest_breath", "Ambient instrumental, soft flowing water texture layered with warm pad, gentle wood-tone accents, BPM: 54, Key: D Major"),
    ("深林寂静", "deep_forest_silence", "forest_breath", "Ambient instrumental, minimal forest hum, very slow drone, occasional distant owl-like tone, BPM: 42, Key: C Minor"),
    ("苔藓与光", "moss_and_light", "forest_breath", "Ambient instrumental, warm dappled-light feeling pad, soft nature texture underneath, BPM: 56, Key: F Major"),
    ("夜行林间", "night_walk_in_woods", "forest_breath", "Ambient instrumental, nocturnal forest ambience, low warm drone, distant soft cricket texture, BPM: 48, Key: E Minor"),
    ("森林呼吸法", "forest_breathing_method", "forest_breath", "Ambient instrumental, slow inhale-exhale paced swelling pad, nature texture bed, BPM: 40, Key: A Minor"),
    ("秋叶林径", "autumn_leaves_path", "forest_breath", "Ambient instrumental, warm autumnal pad tones, soft rustling-leaves texture, gentle unhurried pace, BPM: 55, Key: D Minor"),
    ("晨曦林间", "forest_at_dawn", "forest_breath", "Ambient instrumental, soft sunrise-feel pad, gentle bird ambience layered subtly, BPM: 58, Key: C Major"),
    ("古树低语", "ancient_tree_whisper", "forest_breath", "Ambient instrumental, deep warm drone evoking old-growth stillness, minimal movement, BPM: 40, Key: G Minor"),

    # ── 海浪冥想 ocean meditation (10) ─────────────────────────────────────
    ("潮汐入梦", "tide_into_dream", "ocean_meditation", "Ambient instrumental, slow ocean wave texture, warm sustained pad, no sudden dynamics, BPM: 44, Key: A Major"),
    ("深海静流", "deep_sea_current", "ocean_meditation", "Ambient instrumental, low sub-bass drone evoking deep water, minimal wave texture, very slow, BPM: 38, Key: E Minor"),
    ("月光海面", "moonlit_sea_surface", "ocean_meditation", "Ambient instrumental, gentle wave texture with shimmering high pad, sparse and airy, BPM: 46, Key: D Major"),
    ("海岸微风", "coastal_breeze", "ocean_meditation", "Ambient instrumental, soft wave and light wind texture, warm mid-range pad, BPM: 50, Key: F Major"),
    ("珊瑚礁梦境", "coral_reef_dream", "ocean_meditation", "Ambient instrumental, dreamy underwater-feel pad, soft bell-like textures, unhurried, BPM: 48, Key: B Major"),
    ("远洋航行", "ocean_voyage", "ocean_meditation", "Ambient instrumental, slow drifting pad evoking open water, minimal wave texture, BPM: 45, Key: C Minor"),
    ("退潮时分", "at_low_tide", "ocean_meditation", "Ambient instrumental, receding wave texture, warm sustained drone, BPM: 42, Key: G Major"),
    ("灯塔守夜", "lighthouse_night_watch", "ocean_meditation", "Ambient instrumental, distant foghorn-like low tone, soft wave texture, warm pad, BPM: 44, Key: D Minor"),
    ("海底静谧", "seabed_stillness", "ocean_meditation", "Ambient instrumental, deep still-water drone, extremely minimal movement, BPM: 36, Key: A Minor"),
    ("浪花轻语", "whisper_of_waves", "ocean_meditation", "Ambient instrumental, gentle foam-wave texture, soft high pad shimmer, BPM: 48, Key: E Major"),

    # ── 颂钵疗愈 singing bowl healing (10) ─────────────────────────────────
    ("颂钵初鸣", "first_bowl_chime", "singing_bowl", "Ambient instrumental, Tibetan singing bowl tones, long resonant decay, sparse and meditative, BPM: 40, Key: D Minor"),
    ("七轮共鸣", "seven_chakra_resonance", "singing_bowl", "Ambient instrumental, layered singing bowl frequencies, warm sustained drone underneath, BPM: 38, Key: C Major"),
    ("藏钵夜曲", "tibetan_bowl_nocturne", "singing_bowl", "Ambient instrumental, singing bowl with soft reverb tail, minimal additional texture, BPM: 36, Key: G Minor"),
    ("疗愈频率", "healing_frequency", "singing_bowl", "Ambient instrumental, low frequency drone with singing bowl overtones, extremely slow, BPM: 34, Key: E Minor"),
    ("水晶钵光", "crystal_bowl_light", "singing_bowl", "Ambient instrumental, crystal bowl shimmering tones, ethereal high pad, BPM: 42, Key: A Major"),
    ("冥想钟声", "meditation_bell", "singing_bowl", "Ambient instrumental, soft bell tones with long decay, warm sustained pad bed, BPM: 40, Key: F Major"),
    ("身心归零", "mind_body_reset", "singing_bowl", "Ambient instrumental, minimal singing bowl strikes spaced far apart, deep silence between, BPM: 30, Key: D Major"),
    ("能量净化", "energy_cleansing", "singing_bowl", "Ambient instrumental, singing bowl layered with soft wind chime, warm undertone, BPM: 38, Key: B Minor"),
    ("禅意钵声", "zen_bowl_tone", "singing_bowl", "Ambient instrumental, single sustained bowl tone with natural decay, near silence, BPM: 32, Key: C Minor"),
    ("月下诵钵", "bowl_chant_under_moon", "singing_bowl", "Ambient instrumental, singing bowl with distant soft hum, meditative pacing, BPM: 36, Key: G Major"),

    # ── 白噪音深眠 white noise deep sleep (10) ─────────────────────────────
    ("纯白噪音", "pure_white_noise", "white_noise", "Ambient instrumental, smooth white noise texture, warm low pad underneath for softness, BPM: no distinct tempo, Key: A Minor"),
    ("棕噪深眠", "brown_noise_deep_sleep", "white_noise", "Ambient instrumental, deep brown noise texture, extremely low and steady, BPM: no distinct tempo, Key: D Minor"),
    ("风扇低鸣", "fan_hum_ambience", "white_noise", "Ambient instrumental, steady fan-hum-like drone texture, warm and consistent, BPM: no distinct tempo, Key: E Minor"),
    ("粉噪静心", "pink_noise_calm", "white_noise", "Ambient instrumental, soft pink noise texture, gentle warm undertone, BPM: no distinct tempo, Key: C Major"),
    ("静电低语", "static_whisper", "white_noise", "Ambient instrumental, soft static-like texture blended with warm pad, minimal variation, BPM: no distinct tempo, Key: F Minor"),
    ("引擎嗡鸣", "engine_hum_ambience", "white_noise", "Ambient instrumental, low steady mechanical-hum-like drone, soothing consistency, BPM: no distinct tempo, Key: G Minor"),
    ("空调轻响", "air_conditioner_ambience", "white_noise", "Ambient instrumental, gentle steady hum texture, warm low frequency bed, BPM: no distinct tempo, Key: A Major"),
    ("深海噪声", "deep_ocean_noise", "white_noise", "Ambient instrumental, sub-bass heavy steady drone evoking deep water pressure, BPM: no distinct tempo, Key: D Major"),
    ("均匀气流", "steady_airflow", "white_noise", "Ambient instrumental, smooth continuous airflow-like texture, no sudden changes, BPM: no distinct tempo, Key: E Major"),
    ("稳定嗡鸣毯", "steady_drone_blanket", "white_noise", "Ambient instrumental, thick warm steady drone layer, enveloping and consistent, BPM: no distinct tempo, Key: B Minor"),
]


def build() -> dict:
    variants = []
    for title, scene_id, category, style_string in TRACKS:
        prompt = (
            f"Instrumental ambient track titled {title}. {style_string}. "
            f"category: {category}, scene: {title}, "
            f"story id sv_deepsleep-{BATCH_DATE}-{category}-{scene_id}, "
            "purely instrumental, absolutely no vocals, no lyrics, seamless loopable feel, "
            "calm and non-intrusive, suitable as background under narration or video, "
            "professional ambient production quality"
        )
        variants.append(
            {
                "title": title,
                "prompt": prompt,
                "style": style_string,
                "category": category,
                "scene": scene_id,
                "no_vocals": True,
            }
        )

    entry = {
        "category": "sv_deepsleep_asmr_00",
        "title": "StateVerge Deep Sleep / ASMR instrumental · part 1",
        "style": "StateVerge Deep Focus, instrumental ambient, no vocals, professional production",
        "prompt": variants[0]["prompt"],
        "no_vocals": True,
        "n_songs": 1,
        "wait_sec": 900,
        "target": len(variants),
        "submissions_per_round": 4,
        "submit_gap": 8,
        "batch_delay": 120,
        "prompt_variants": variants,
        "batch_version": "deepsleep_asmr_v1",
        "genre": "deepsleep_asmr",
    }
    return entry


def main() -> int:
    entry = build()
    OUT.write_text(json.dumps([entry], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(entry['prompt_variants'])} tracks to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
