#!/usr/bin/env python3
"""Build StateVerge Pure Piano instrumental catalog, part 1 of 2 (50 of 100).

Solo/near-solo piano, no vocals, no lyrics. 10 style categories x 5 tracks
each in this file (the other 5 per category in part 2), spanning minimalist,
romantic, jazz-tinged, classical-leaning, sparse/ambient, expressive,
meditative, nostalgic, light/playful, and dark/moody piano.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_pure_piano_catalog_01.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

# (title, scene_id, category, style_string)
TRACKS: list[tuple[str, str, str, str]] = [
    # ── 极简钢琴 minimalist (5) ────────────────────────────────────────────
    ("留白", "negative_space", "minimalist", "Solo piano, extremely sparse minimalist phrasing, long silences between notes, soft una corda tone, BPM: 48, Key: C Major"),
    ("单音行走", "single_note_walk", "minimalist", "Solo piano, single sustained notes with slow melodic movement, minimalist repetition, BPM: 50, Key: A Minor"),
    ("呼吸间隙", "space_between_breaths", "minimalist", "Solo piano, minimal Satie-esque phrasing, unhurried and spacious, BPM: 46, Key: D Major"),
    ("重复的宁静", "repeating_calm", "minimalist", "Solo piano, gentle repeating motif with subtle variation, meditative minimalism, BPM: 52, Key: E Minor"),
    ("静止的音符", "still_notes", "minimalist", "Solo piano, very slow single-note melody, soft pedal throughout, BPM: 44, Key: G Major"),

    # ── 浪漫抒情 romantic (5) ──────────────────────────────────────────────
    ("月夜情书", "moonlit_love_letter", "romantic", "Solo piano, romantic ballad phrasing, warm expressive dynamics, flowing legato, BPM: 62, Key: D Major"),
    ("初雪心动", "first_snow_heartbeat", "romantic", "Solo piano, tender romantic melody, gentle rubato, warm reverb, BPM: 58, Key: F Major"),
    ("拥抱前奏", "prelude_to_an_embrace", "romantic", "Solo piano, sweeping romantic arpeggios, soft dynamic swells, BPM: 64, Key: A Major"),
    ("心跳的旋律", "melody_of_a_heartbeat", "romantic", "Solo piano, intimate romantic phrasing, close-mic warmth, BPM: 60, Key: B Minor"),
    ("温柔誓言", "gentle_promise", "romantic", "Solo piano, lush romantic chords, unhurried tempo, tender dynamics, BPM: 56, Key: E Major"),

    # ── 爵士即兴 jazz-tinged (5) ───────────────────────────────────────────
    ("深夜爵士吧", "late_night_jazz_bar", "jazz_tinged", "Solo piano, late-night jazz voicings, relaxed swing feel, soft brushed dynamics, BPM: 68, Key: F Major"),
    ("蓝调独白", "blues_soliloquy", "jazz_tinged", "Solo piano, bluesy jazz phrasing, laid-back groove, expressive left-hand walking bass, BPM: 66, Key: C Minor"),
    ("即兴漫步", "improvised_wander", "jazz_tinged", "Solo piano, loose jazz improvisation feel, gentle syncopation, BPM: 70, Key: G Major"),
    ("烟雾缭绕", "smoky_haze", "jazz_tinged", "Solo piano, smoky jazz club atmosphere, extended chords, unhurried, BPM: 64, Key: D Minor"),
    ("午夜蓝调", "midnight_blue_note", "jazz_tinged", "Solo piano, moody jazz-blues fusion, sparse left hand, expressive right hand, BPM: 62, Key: A Minor"),

    # ── 古典风格 classical-leaning (5) ─────────────────────────────────────
    ("夜曲遗风", "nocturne_legacy", "classical", "Solo piano, Chopin-inspired nocturne style, flowing romantic classical phrasing, BPM: 58, Key: E Flat Major"),
    ("练习曲之光", "etude_of_light", "classical", "Solo piano, classical etude-style arpeggios, technical but gentle, BPM: 72, Key: C Major"),
    ("前奏曲的静谧", "quiet_prelude", "classical", "Solo piano, Debussy-inspired impressionist harmony, dreamy and fluid, BPM: 54, Key: D Flat Major"),
    ("古典摇篮曲", "classical_lullaby", "classical", "Solo piano, classical lullaby form, gentle rocking rhythm, BPM: 50, Key: F Major"),
    ("即兴幻想曲", "impromptu_fantasy", "classical", "Solo piano, Schubert-inspired impromptu style, expressive and flowing, BPM: 60, Key: A Flat Major"),

    # ── 空灵留白 sparse/ambient (5) ────────────────────────────────────────
    ("云端琴音", "piano_above_the_clouds", "sparse_ambient", "Solo piano with subtle ambient reverb tail, ethereal and sparse, BPM: 46, Key: B Major"),
    ("水面倒影", "reflection_on_water", "sparse_ambient", "Solo piano, delicate sparse notes with long decay, watery reverb, BPM: 48, Key: D Major"),
    ("雾中琴声", "piano_in_the_mist", "sparse_ambient", "Solo piano, hazy soft-focus tone, minimal note density, BPM: 44, Key: G Minor"),
    ("光影交错", "interplay_of_light_and_shadow", "sparse_ambient", "Solo piano, sparse impressionist phrasing with ambient shimmer, BPM: 50, Key: A Major"),
    ("寂静回声", "silent_echo", "sparse_ambient", "Solo piano, minimal notes with cavernous reverb, deeply spacious, BPM: 42, Key: E Minor"),

    # ── 情感诉说 expressive (5) ────────────────────────────────────────────
    ("未寄出的信", "the_unsent_letter", "expressive", "Solo piano, deeply expressive rubato, emotional dynamic swells, BPM: 56, Key: C Minor"),
    ("眼泪与钢琴", "tears_and_piano", "expressive", "Solo piano, raw emotional phrasing, expressive dynamics from soft to full, BPM: 54, Key: D Minor"),
    ("释怀之后", "after_letting_go", "expressive", "Solo piano, cathartic emotional arc, builds then resolves gently, BPM: 58, Key: F Minor"),
    ("说不出的话", "words_left_unsaid", "expressive", "Solo piano, tender hesitant phrasing, expressive pauses, BPM: 52, Key: A Minor"),
    ("心事重重", "heavy_hearted", "expressive", "Solo piano, weighty emotional chords, slow expressive tempo, BPM: 50, Key: G Minor"),

    # ── 冥想静心 meditative (5) ────────────────────────────────────────────
    ("正念琴键", "mindful_keys", "meditative", "Solo piano, meditative slow phrasing, breathing-paced dynamics, BPM: 40, Key: C Major"),
    ("内观之音", "sound_of_introspection", "meditative", "Solo piano, contemplative minimal phrasing, long pauses for reflection, BPM: 38, Key: D Major"),
    ("禅意琴音", "zen_piano_tone", "meditative", "Solo piano, sparse zen-like notes, deep stillness between phrases, BPM: 36, Key: A Major"),
    ("静观呼吸", "watching_the_breath", "meditative", "Solo piano, slow meditative melody matching a breathing rhythm, BPM: 40, Key: E Major"),
    ("心的归处", "where_the_heart_settles", "meditative", "Solo piano, calm resolving phrases, meditative and grounding, BPM: 42, Key: F Major"),

    # ── 怀旧追忆 nostalgic (5) ─────────────────────────────────────────────
    ("老照片里的琴声", "piano_in_old_photographs", "nostalgic", "Solo piano, warm nostalgic tone with slight tape-wobble character, BPM: 56, Key: D Major"),
    ("童年的旋律", "melody_of_childhood", "nostalgic", "Solo piano, simple nostalgic melody, music-box-like innocence, BPM: 60, Key: C Major"),
    ("旧时光的钢琴", "piano_of_old_times", "nostalgic", "Solo piano, warm vintage upright piano tone, gentle nostalgic phrasing, BPM: 54, Key: G Major"),
    ("记忆的琴房", "the_piano_room_of_memory", "nostalgic", "Solo piano, soft room ambience, wistful familiar-feeling melody, BPM: 52, Key: A Major"),
    ("故乡的钢琴", "the_piano_back_home", "nostalgic", "Solo piano, warm homely tone, simple comforting melody, BPM: 58, Key: F Major"),

    # ── 轻盈灵动 light/playful (5) ─────────────────────────────────────────
    ("晨光跳跃", "morning_light_skip", "light_playful", "Solo piano, light bouncy phrasing, gentle playful rhythm, BPM: 78, Key: C Major"),
    ("微风与琴", "breeze_and_piano", "light_playful", "Solo piano, airy light touch, quick delicate runs, BPM: 82, Key: D Major"),
    ("小步舞曲", "little_dance_step", "light_playful", "Solo piano, playful waltz-like lilt, light staccato touches, BPM: 84, Key: G Major"),
    ("阳光碎片", "fragments_of_sunlight", "light_playful", "Solo piano, sparkling light phrasing, cheerful but gentle, BPM: 80, Key: A Major"),
    ("雀跃时光", "a_joyful_moment", "light_playful", "Solo piano, upbeat but soft playful melody, bright tone, BPM: 76, Key: F Major"),

    # ── 暗色忧郁 dark/moody (5) ────────────────────────────────────────────
    ("暗夜独行", "walking_alone_at_night", "dark_moody", "Solo piano, dark moody minor phrasing, low register emphasis, BPM: 48, Key: C Minor"),
    ("阴影中的琴声", "piano_in_shadow", "dark_moody", "Solo piano, brooding minor key tone, sparse and heavy, BPM: 44, Key: D Minor"),
    ("孤独回廊", "corridor_of_solitude", "dark_moody", "Solo piano, melancholic minor phrasing, distant reverb, BPM: 46, Key: G Minor"),
    ("无声呐喊", "silent_scream", "dark_moody", "Solo piano, intense low dark chords, restrained but heavy emotion, BPM: 50, Key: A Minor"),
    ("深渊之光", "light_in_the_abyss", "dark_moody", "Solo piano, dark opening resolving to a faint hopeful tone, BPM: 48, Key: E Minor"),
]


def build() -> dict:
    variants = []
    for title, scene_id, category, style_string in TRACKS:
        prompt = (
            f"Solo piano instrumental track titled {title}. {style_string}. "
            f"category: {category}, scene: {title}, "
            f"story id sv_purepiano-{BATCH_DATE}-{category}-{scene_id}, "
            "purely instrumental solo piano, absolutely no vocals, no lyrics, no other instruments, "
            "natural acoustic piano tone, professional recording quality"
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
        "category": "sv_pure_piano_00",
        "title": "StateVerge Pure Piano instrumental · part 1",
        "style": "StateVerge Pure Piano, solo piano, no vocals, professional production",
        "prompt": variants[0]["prompt"],
        "no_vocals": True,
        "n_songs": 1,
        "wait_sec": 900,
        "target": len(variants),
        "submissions_per_round": 4,
        "submit_gap": 8,
        "batch_delay": 120,
        "prompt_variants": variants,
        "batch_version": "pure_piano_v1",
        "genre": "pure_piano",
    }
    return entry


def main() -> int:
    entry = build()
    OUT.write_text(json.dumps([entry], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(entry['prompt_variants'])} tracks to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
