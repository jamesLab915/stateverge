"""SONG_BRIEF builder for tipsy public domain re-arrangements."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from public_domain_music.config import BRIEFS_DIR, DEFAULT_SUNO_DURATION_SEC, FULL_SONG_PROMPT_SUFFIX

_LYRICS: dict[str, str] = {
    "pd_zh_molihua": (
        "[Intro]\n(soft Rhodes intro)\n\n"
        "[Verse 1]\n好一朵美丽的茉莉花\n好一朵美丽芬芳茉莉花\n人人采花都经不过\n让我来将你摘下\n\n"
        "[Chorus]\n茉莉花开 微醺夜里开\n让我来将你摘下\n送给别人家\n\n"
        "[Verse 2]\n我有心采一朵戴\n又怕看花的人儿要将我骂\n我有心采一朵戴\n又怕旁人笑话\n\n"
        "[Chorus]\n茉莉花开 微醺夜里开\n让我来将你摘下\n送给别人家\n\n"
        "[Bridge]\n好一朵茉莉好一朵花\n好一朵茉莉花\n\n"
        "[Outro]\n微醺夜里 茉莉香在\n(fade out gently)"
    ),
    "pd_zh_caiyunzhuiyue": (
        "[Intro]\n(soft piano and guzheng)\n\n"
        "[Verse 1]\n彩云追月 月在云端\n晚风轻轻 吹过港湾\n灯影摇晃 像旧时光\n一杯淡酒 心渐微醺\n\n"
        "[Chorus]\n追月呀追月\n微醺夜里 梦也温柔\n粤语低唱 旧城灯影\n\n"
        "[Verse 2]\n珠江水畔 夜未眠\n弦声轻拨 意绵绵\n故人何在 云水间\n且将心事 付流年\n\n"
        "[Chorus]\n追月呀追月\n微醺夜里 梦也温柔\n粤语低唱 旧城灯影\n\n"
        "[Bridge]\n月儿圆呀 心儿远\n微醺时候 不需太多语言\n\n"
        "[Outro]\n追月呀追月\n(fade with nylon guitar)"
    ),
}

_VERSION_SUFFIX = {
    "A": "warm lounge mix",
    "B": "intimate late-night mix",
    "C": "dreamy spacious mix",
}


def _build_prompt(brief: dict[str, Any]) -> str:
    parts = [
        f"Original public domain Chinese {'folk' if 'folk' in brief.get('melody_strategy','') else 'melody'} reimagined as tipsy lounge.",
        f"{brief['mood']}.",
        f"{brief['target_bpm']} BPM.",
        brief.get("vocal_style") or "instrumental focus",
        brief.get("instrumentation", ""),
        "New original arrangement and new recording.",
        "Complete full-length song with intro, verses, chorus, bridge, outro.",
        f"Target duration {brief.get('target_duration_sec', DEFAULT_SUNO_DURATION_SEC) // 60} minutes, not a short loop.",
        FULL_SONG_PROMPT_SUFFIX,
        "maj7 and m7 harmony, restrained dynamics, urban midnight.",
        "No imitation of any modern artist or famous recording.",
        brief.get("do_not_copy", ""),
    ]
    return " ".join(p for p in parts if p)


def build_song_briefs(
    *,
    candidate: dict[str, Any],
    dna: dict[str, Any],
    rights_record: dict[str, Any],
    tipsy_style: str,
    preservation_level: str,
    version_labels: tuple[str, ...] = ("A", "B", "C"),
) -> list[dict[str, Any]]:
    track_id = candidate["track_id"]
    lang = candidate.get("language", "Mandarin")
    dialect = candidate.get("dialect", "")
    instrumental = candidate.get("instrumental_only") or lang.lower() == "instrumental"
    bpm_base = int(dna.get("tempo_estimate") or 82)
    bpm_map = {"A": bpm_base, "B": bpm_base - 4, "C": bpm_base - 8}

    style_profiles = {
        "TIPSY_A": {
            "mood": "urban night lounge, warm Rhodes, clean guitar, soft brushed drums",
            "instrumentation": "Rhodes, round bass, minimal drums, clean guitar, room ambience",
            "vocal_style": "dreamy intimate Mandarin vocal" if not instrumental else "none — rich melodic lead",
        },
        "TIPSY_B": {
            "mood": "Lingnan old-town tipsy warmth, soft piano, nylon guitar, subtle guzheng color",
            "instrumentation": "soft piano, nylon guitar, light guzheng accents, warm bass, brush kit",
            "vocal_style": "soft natural Cantonese vocal" if not instrumental else "none",
        },
        "TIPSY_C": {
            "mood": "dreamy oriental ambient, floating harmony, minimal beat, cinematic night",
            "instrumentation": "ambient pads, soft erhu or guzheng fragment, muted piano, subtle electronics",
            "vocal_style": "ethereal floating vocal or none",
        },
    }
    prof = style_profiles.get(tipsy_style, style_profiles["TIPSY_A"])

    preservation_map = {
        "A": "recognizable public domain melody with new tempo harmony rhythm instrumentation",
        "B": "keep main hook and contour, freely reharmonize",
        "C": "inspired-by mode and phrase DNA only, new composition",
    }

    briefs: list[dict[str, Any]] = []
    for ver in version_labels:
        song_id = f"{track_id}_tipsy_{tipsy_style.lower()}_{ver}"
        lyrics_policy = "public_domain_lyrics_new_performance" if not instrumental else "instrumental_no_lyrics"
        brief = {
            "song_id": song_id,
            "source_track_id": track_id,
            "language": lang,
            "dialect": dialect,
            "preservation_level": preservation_level,
            "tipsy_style": tipsy_style,
            "target_bpm": bpm_map.get(ver, bpm_base),
            "mood": prof["mood"] + f", {_VERSION_SUFFIX[ver]}",
            "energy": "low_to_medium",
            "melody_strategy": preservation_map[preservation_level],
            "harmony_strategy": "maj7 m7 6/9 add9, secondary dominants, chromatic passing",
            "rhythm_strategy": "loose behind-the-beat, soft kick brush snare",
            "instrumentation": prof["instrumentation"],
            "vocal_style": prof["vocal_style"] if not instrumental else "instrumental — no vocals",
            "lyrics_policy": lyrics_policy,
            "intro_target": "8-16s atmospheric",
            "hook_target": dna.get("hook_phrase", candidate.get("original_title")),
            "target_duration": "3:30-4:00",
            "target_duration_sec": DEFAULT_SUNO_DURATION_SEC,
            "structure": "intro-verse-chorus-verse-chorus-bridge-outro",
            "do_not_copy": (
                "Do not copy any modern singer, Cantonese pop star, CCTV gala version, "
                "or commercial recording arrangement."
            ),
            "version_label": ver,
            "no_vocals": instrumental,
            "public_domain_lineage_id": f"PDCN-V1-{track_id}-{ver}",
        }
        brief["generation_prompt"] = _build_prompt(brief)
        if not instrumental and track_id in _LYRICS:
            brief["lyrics"] = _LYRICS[track_id]
        briefs.append(brief)
    return briefs


def save_song_briefs(briefs: list[dict[str, Any]]) -> list[Path]:
    BRIEFS_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for b in briefs:
        p = BRIEFS_DIR / f"{b['song_id']}.json"
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
        paths.append(p)
    return paths
