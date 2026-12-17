#!/usr/bin/env python3
"""Build StateVerge Pure Piano instrumental catalog, part 2 of 2 (remaining 50 of 100)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_pure_piano_catalog_02.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str]] = [
    # ── 极简钢琴 minimalist (5) ────────────────────────────────────────────
    ("空白页", "blank_page", "minimalist", "Solo piano, extremely minimal phrasing, one note at a time, generous silence, BPM: 45, Key: A Major"),
    ("呼吸的琴键", "breathing_keys", "minimalist", "Solo piano, minimalist repeating figure, subtle dynamic breathing, BPM: 48, Key: D Minor"),
    ("极简夜色", "minimal_nightfall", "minimalist", "Solo piano, sparse nocturnal minimalism, soft sustain pedal, BPM: 44, Key: F Major"),
    ("留一个音符", "leave_one_note", "minimalist", "Solo piano, single note phrases with long resonance, extremely calm, BPM: 42, Key: C Minor"),
    ("空间与静默", "space_and_silence", "minimalist", "Solo piano, Arvo Part-inspired minimalism, tintinnabuli-like clarity, BPM: 46, Key: E Major"),

    # ── 浪漫抒情 romantic (5) ──────────────────────────────────────────────
    ("玫瑰色黄昏", "rose_colored_dusk", "romantic", "Solo piano, warm romantic evening tone, flowing melodic lines, BPM: 60, Key: D Flat Major"),
    ("红线牵引", "the_red_thread", "romantic", "Solo piano, tender destined-love feel, gentle building romantic phrases, BPM: 58, Key: B Flat Major"),
    ("情书未完", "unfinished_love_letter", "romantic", "Solo piano, hesitant romantic melody, soft dynamic swells, BPM: 56, Key: G Major"),
    ("暖光下的告白", "confession_under_warm_light", "romantic", "Solo piano, sincere warm romantic tone, unhurried tempo, BPM: 62, Key: C Major"),
    ("拥抱的温度", "warmth_of_an_embrace", "romantic", "Solo piano, cozy romantic chords, gentle rubato phrasing, BPM: 60, Key: A Major"),

    # ── 爵士即兴 jazz-tinged (5) ───────────────────────────────────────────
    ("雨天爵士馆", "rainy_day_jazz_lounge", "jazz_tinged", "Solo piano, mellow jazz voicings with rain-day mood, relaxed swing, BPM: 66, Key: E Flat Major"),
    ("即兴午后", "improvised_afternoon", "jazz_tinged", "Solo piano, loose afternoon jazz improvisation, gentle syncopated rhythm, BPM: 68, Key: F Major"),
    ("低语的琴键", "keys_that_whisper", "jazz_tinged", "Solo piano, soft jazz ballad phrasing, intimate dynamics, BPM: 64, Key: B Flat Minor"),
    ("城市爵士夜", "city_jazz_night", "jazz_tinged", "Solo piano, urban late-night jazz feel, walking left-hand bass line, BPM: 70, Key: D Major"),
    ("即兴对话", "improvised_conversation", "jazz_tinged", "Solo piano, call-and-response jazz phrasing, playful but relaxed, BPM: 72, Key: G Minor"),

    # ── 古典风格 classical-leaning (5) ─────────────────────────────────────
    ("悲怆的温柔", "tender_pathetique", "classical", "Solo piano, Beethoven-inspired slow movement style, tender and expressive, BPM: 54, Key: C Sharp Minor"),
    ("摇篮曲变奏", "lullaby_variation", "classical", "Solo piano, classical variation form on a simple lullaby theme, BPM: 52, Key: F Major"),
    ("船歌", "barcarolle", "classical", "Solo piano, Chopin barcarolle-inspired rocking 6/8 feel, flowing and warm, BPM: 56, Key: F Sharp Major"),
    ("幻想即兴曲", "fantasie_impromptu_echo", "classical", "Solo piano, romantic-era fantasia style, flowing arpeggiated passages, BPM: 66, Key: C Sharp Minor"),
    ("小奏鸣曲", "little_sonatina", "classical", "Solo piano, classical sonatina simplicity, elegant and clear phrasing, BPM: 62, Key: G Major"),

    # ── 空灵留白 sparse/ambient (5) ────────────────────────────────────────
    ("薄雾之上", "above_the_haze", "sparse_ambient", "Solo piano, airy sparse phrasing with soft ambient wash, BPM: 44, Key: A Flat Major"),
    ("玻璃回音", "glass_echo", "sparse_ambient", "Solo piano, crystalline sparse notes, long shimmering decay, BPM: 46, Key: E Major"),
    ("远方灯塔", "distant_lighthouse", "sparse_ambient", "Solo piano, minimal phrasing evoking distant light, spacious reverb, BPM: 42, Key: D Minor"),
    ("虚空回响", "resonance_in_the_void", "sparse_ambient", "Solo piano, extremely sparse notes in vast reverberant space, BPM: 40, Key: B Minor"),
    ("半透明", "translucent", "sparse_ambient", "Solo piano, delicate soft-focus tone, minimal harmonic movement, BPM: 45, Key: C Major"),

    # ── 情感诉说 expressive (5) ────────────────────────────────────────────
    ("崩溃边缘", "on_the_edge", "expressive", "Solo piano, intense emotional build, dynamic contrast from whisper to full, BPM: 58, Key: D Minor"),
    ("终于放下", "finally_letting_go", "expressive", "Solo piano, cathartic release arc, tension resolving into calm, BPM: 54, Key: A Minor"),
    ("疼痛之后", "after_the_pain", "expressive", "Solo piano, weighty opening softening into tenderness, BPM: 52, Key: F Minor"),
    ("说给自己听", "spoken_to_myself", "expressive", "Solo piano, intimate confessional phrasing, close and raw, BPM: 50, Key: C Minor"),
    ("眼底的风暴", "storm_behind_the_eyes", "expressive", "Solo piano, restrained turbulent emotion, dynamic swells, BPM: 56, Key: G Minor"),

    # ── 冥想静心 meditative (5) ────────────────────────────────────────────
    ("此刻当下", "this_present_moment", "meditative", "Solo piano, grounding meditative phrasing, unhurried presence, BPM: 38, Key: D Major"),
    ("放下执念", "letting_go_of_attachment", "meditative", "Solo piano, slow releasing phrases, meditative stillness, BPM: 36, Key: A Major"),
    ("澄澈之心", "clear_hearted", "meditative", "Solo piano, pure simple meditative tone, spacious and calm, BPM: 40, Key: C Major"),
    ("寂静之声", "sound_of_stillness", "meditative", "Solo piano, near-silent meditative phrasing, deep pauses, BPM: 34, Key: E Major"),
    ("归零呼吸", "reset_breath", "meditative", "Solo piano, slow breathing-paced meditative melody, grounding, BPM: 38, Key: F Major"),

    # ── 怀旧追忆 nostalgic (5) ─────────────────────────────────────────────
    ("旧信纸", "old_letter_paper", "nostalgic", "Solo piano, warm nostalgic tone with gentle wistfulness, BPM: 54, Key: E Major"),
    ("外婆的钢琴", "grandmothers_piano", "nostalgic", "Solo piano, warm vintage tone, simple heartfelt melody, BPM: 50, Key: C Major"),
    ("昔日校园", "the_schoolyard_of_the_past", "nostalgic", "Solo piano, gentle nostalgic youthful melody, BPM: 58, Key: G Major"),
    ("时光信箱", "mailbox_of_time", "nostalgic", "Solo piano, wistful memory-toned phrasing, soft warmth, BPM: 52, Key: D Major"),
    ("褪色的相册", "faded_photo_album", "nostalgic", "Solo piano, sepia-toned nostalgic melody, gentle and warm, BPM: 56, Key: A Major"),

    # ── 轻盈灵动 light/playful (5) ─────────────────────────────────────────
    ("蝴蝶起舞", "butterfly_dance", "light_playful", "Solo piano, light fluttering phrasing, playful and delicate, BPM: 82, Key: D Major"),
    ("彩虹之后", "after_the_rainbow", "light_playful", "Solo piano, bright cheerful melody, gentle bounce, BPM: 80, Key: C Major"),
    ("轻快脚步", "light_footsteps", "light_playful", "Solo piano, playful walking rhythm, bright touch, BPM: 84, Key: G Major"),
    ("泡泡糖旋律", "bubblegum_melody", "light_playful", "Solo piano, sweet simple playful tune, light staccato, BPM: 86, Key: F Major"),
    ("春日跳跃", "spring_skip", "light_playful", "Solo piano, cheerful springtime bounce, light and airy, BPM: 78, Key: A Major"),

    # ── 暗色忧郁 dark/moody (5) ────────────────────────────────────────────
    ("破碎的镜子", "shattered_mirror", "dark_moody", "Solo piano, fragmented dark phrasing, dissonant undertones resolving softly, BPM: 46, Key: F Minor"),
    ("无光房间", "the_room_without_light", "dark_moody", "Solo piano, heavy minor chords, sparse and haunting, BPM: 44, Key: C Minor"),
    ("最后的低语", "the_last_whisper", "dark_moody", "Solo piano, mournful minor melody, very slow and restrained, BPM: 42, Key: D Minor"),
    ("沉默的重量", "the_weight_of_silence", "dark_moody", "Solo piano, dark spacious low chords, minimal movement, BPM: 40, Key: G Minor"),
    ("灰烬之歌", "song_of_ashes", "dark_moody", "Solo piano, somber minor tone easing toward faint warmth, BPM: 48, Key: B Minor"),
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
        "category": "sv_pure_piano_01",
        "title": "StateVerge Pure Piano instrumental · part 2",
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
