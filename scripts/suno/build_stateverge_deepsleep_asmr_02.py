#!/usr/bin/env python3
"""Build StateVerge Deep Focus channel — deep sleep / ASMR instrumental catalog, part 2 of 2."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_deepsleep_asmr_catalog_02.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str]] = [
    # ── 篝火夜话 campfire night (10) ───────────────────────────────────────
    ("篝火轻响", "campfire_crackle", "campfire_night", "Ambient instrumental, soft crackling fire texture, warm acoustic guitar pad underneath, unhurried, BPM: 54, Key: D Major"),
    ("木屋夜炉", "cabin_night_fireplace", "campfire_night", "Ambient instrumental, gentle fireplace crackle, warm sustained pad, cozy and enveloping, BPM: 50, Key: A Major"),
    ("星夜篝火", "starry_night_campfire", "campfire_night", "Ambient instrumental, fire crackle blended with soft night-sky synth pad, sparse and warm, BPM: 48, Key: G Major"),
    ("旷野火光", "wilderness_firelight", "campfire_night", "Ambient instrumental, distant fire crackle texture, warm low drone, unhurried pace, BPM: 46, Key: E Minor"),
    ("温暖壁炉", "warm_hearth", "campfire_night", "Ambient instrumental, close fireplace crackle, soft felt piano touches, cozy domestic feel, BPM: 52, Key: F Major"),
    ("营地夜话", "campsite_night_chat", "campfire_night", "Ambient instrumental, fire texture with gentle warm string pad, relaxed pacing, BPM: 55, Key: D Minor"),
    ("炭火微光", "ember_glow", "campfire_night", "Ambient instrumental, soft ember-crackle texture, minimal warm drone, very slow, BPM: 44, Key: C Major"),
    ("山间篝火", "mountain_campfire", "campfire_night", "Ambient instrumental, fire crackle with distant mountain-wind texture, warm pad, BPM: 50, Key: B Minor"),
    ("篝火故事", "campfire_story", "campfire_night", "Ambient instrumental, gentle crackling fire, soft acoustic guitar arpeggio, storytelling pace, BPM: 58, Key: G Major"),
    ("冬夜炉火", "winter_night_fire", "campfire_night", "Ambient instrumental, warm crackling fire texture, sustained cello-like pad, BPM: 48, Key: A Minor"),

    # ── 星空漂浮 starry float (10) ─────────────────────────────────────────
    ("星河漂浮", "galaxy_float", "starry_float", "Ambient instrumental, spacey synth pad with slow shimmering texture, weightless feel, BPM: 42, Key: E Major"),
    ("银河低语", "milky_way_whisper", "starry_float", "Ambient instrumental, ethereal high synth shimmer over deep warm drone, BPM: 40, Key: A Major"),
    ("失重星空", "weightless_stars", "starry_float", "Ambient instrumental, floating synth pad, minimal movement, dreamlike stillness, BPM: 38, Key: D Major"),
    ("流星轻语", "shooting_star_whisper", "starry_float", "Ambient instrumental, sparse shimmering high tones over soft sustained pad, BPM: 44, Key: C Major"),
    ("宇宙静谧", "cosmic_stillness", "starry_float", "Ambient instrumental, vast slow-moving drone, minimal texture, deep space feel, BPM: 36, Key: F Minor"),
    ("夜空拥抱", "night_sky_embrace", "starry_float", "Ambient instrumental, warm enveloping synth pad, gentle shimmer accents, BPM: 46, Key: B Major"),
    ("星尘漫游", "stardust_wander", "starry_float", "Ambient instrumental, slow drifting synth texture, sparse melodic touches, BPM: 42, Key: G Major"),
    ("月轨漂移", "lunar_orbit_drift", "starry_float", "Ambient instrumental, gentle orbital-feel pad, slow harmonic movement, BPM: 40, Key: D Minor"),
    ("极光之梦", "aurora_dream", "starry_float", "Ambient instrumental, shimmering evolving synth texture, dreamy and slow, BPM: 44, Key: A Minor"),
    ("深空回响", "deep_space_echo", "starry_float", "Ambient instrumental, distant echoing synth tones over deep drone, BPM: 38, Key: E Minor"),

    # ── 温暖钢琴眠 warm piano sleep (10) ───────────────────────────────────
    ("月光独奏", "moonlight_solo", "warm_piano", "Ambient instrumental, solo felt piano, slow sparse phrasing, soft room reverb, BPM: 55, Key: C Major"),
    ("静谧琴声", "quiet_piano_tone", "warm_piano", "Ambient instrumental, gentle solo piano with warm sustain pedal, unhurried melody, BPM: 52, Key: A Minor"),
    ("夜曲低语", "nocturne_whisper", "warm_piano", "Ambient instrumental, soft classical-leaning piano phrasing, slow and tender, BPM: 50, Key: D Minor"),
    ("暖光琴键", "warm_light_keys", "warm_piano", "Ambient instrumental, warm felt piano with subtle string pad underneath, BPM: 54, Key: F Major"),
    ("安眠旋律", "sleep_melody", "warm_piano", "Ambient instrumental, minimal piano phrases with long pauses, very calm, BPM: 48, Key: G Major"),
    ("窗边钢琴", "piano_by_window", "warm_piano", "Ambient instrumental, soft piano with distant ambient room tone, gentle pace, BPM: 56, Key: E Major"),
    ("摇篮琴声", "lullaby_piano_tone", "warm_piano", "Ambient instrumental, simple lullaby-like piano motif, slow and repetitive comfort, BPM: 50, Key: D Major"),
    ("低语琴弦", "whispering_piano_strings", "warm_piano", "Ambient instrumental, piano layered with soft sustained strings, tender dynamics, BPM: 52, Key: B Minor"),
    ("夜半独白", "midnight_soliloquy", "warm_piano", "Ambient instrumental, sparse expressive piano, long reverb tail, BPM: 46, Key: A Major"),
    ("温柔终章", "gentle_finale", "warm_piano", "Ambient instrumental, warm resolving piano phrases, peaceful closing feel, BPM: 50, Key: C Minor"),

    # ── 城市夜雨 city night rain (10) ──────────────────────────────────────
    ("城市夜色", "city_night_hue", "city_night_rain", "Ambient instrumental, soft rain over distant city hum, warm synth pad, unhurried, BPM: 50, Key: D Minor"),
    ("车流微光", "traffic_glow", "city_night_rain", "Ambient instrumental, distant muffled traffic texture, gentle rain layer, warm pad, BPM: 52, Key: A Minor"),
    ("霓虹雨夜", "neon_rainy_night", "city_night_rain", "Ambient instrumental, soft synth pad evoking neon glow, light rain texture, BPM: 48, Key: E Minor"),
    ("阳台听雨", "listening_rain_on_balcony", "city_night_rain", "Ambient instrumental, close rain texture with distant urban hum, warm undertone, BPM: 50, Key: F Major"),
    ("深夜街角", "midnight_street_corner", "city_night_rain", "Ambient instrumental, soft ambient city hum, sparse rain texture, minimal movement, BPM: 46, Key: G Minor"),
    ("公寓窗景", "apartment_window_view", "city_night_rain", "Ambient instrumental, gentle rain with warm indoor-feel pad, cozy contrast to city outside, BPM: 52, Key: C Major"),
    ("雨中霓虹", "neon_in_the_rain", "city_night_rain", "Ambient instrumental, shimmering synth pad with rain texture layered, BPM: 48, Key: A Major"),
    ("夜城低语", "night_city_whisper", "city_night_rain", "Ambient instrumental, distant city ambience with soft rain, warm sustained drone, BPM: 44, Key: D Major"),
    ("末班车窗外", "outside_the_last_train", "city_night_rain", "Ambient instrumental, soft rhythmic rain texture evoking train motion, warm pad, BPM: 55, Key: E Major"),
    ("屋顶听城", "rooftop_listening_to_city", "city_night_rain", "Ambient instrumental, gentle rain with distant city hum, spacious reverb, BPM: 46, Key: B Minor"),

    # ── 深呼吸冥想 deep breath meditation (10) ─────────────────────────────
    ("四七八呼吸", "478_breathing", "breath_meditation", "Ambient instrumental, slow paced pad swells matching a 4-7-8 breathing rhythm, calm and steady, BPM: 40, Key: C Major"),
    ("腹式呼吸引导", "diaphragm_breathing_guide", "breath_meditation", "Ambient instrumental, gentle rising and falling pad texture, breathing pace, BPM: 38, Key: A Major"),
    ("正念呼吸", "mindful_breathing", "breath_meditation", "Ambient instrumental, minimal sustained tones with slow natural swells, BPM: 36, Key: D Minor"),
    ("身体扫描", "body_scan_meditation", "breath_meditation", "Ambient instrumental, gentle evolving pad, unhurried and spacious, BPM: 34, Key: F Major"),
    ("放松引导音", "relaxation_guide_tone", "breath_meditation", "Ambient instrumental, warm sustained drone with soft swelling dynamics, BPM: 38, Key: G Major"),
    ("平静之息", "breath_of_calm", "breath_meditation", "Ambient instrumental, slow breathing-paced synth swells, minimal texture, BPM: 40, Key: E Minor"),
    ("入睡呼吸法", "sleep_breathing_method", "breath_meditation", "Ambient instrumental, extremely slow pad movement, near-static calm, BPM: 32, Key: A Minor"),
    ("清晨静息", "morning_stillness", "breath_meditation", "Ambient instrumental, soft warm pad with gentle rising dynamics, BPM: 42, Key: C Major"),
    ("冥想深潜", "meditation_deep_dive", "breath_meditation", "Ambient instrumental, deep low drone with slow breathing-paced swells, BPM: 34, Key: D Major"),
    ("呼吸与光", "breath_and_light", "breath_meditation", "Ambient instrumental, gentle luminous pad with slow steady pulse, BPM: 38, Key: B Major"),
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
        "category": "sv_deepsleep_asmr_01",
        "title": "StateVerge Deep Sleep / ASMR instrumental · part 2",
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
