"""Generate data-driven style briefs from YouTube research → per-channel outputs."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from agents.config_loader import CODE_ROOT
from agents.trend_drive.paths import REPO_STYLE_BRIEFS, ensure_trend_drive_dirs, trend_drive_paths
from agents.trend_drive.youtube_research import ROUTING_CONFIG, load_yaml

RESEARCH_CONFIG = CODE_ROOT / "config" / "trend_drive" / "youtube_research.yaml"

# Curated Suno specs per niche (research refines titles/tags, not core sonic identity)
NICHE_BRIEF_SPECS: dict[str, dict[str, Any]] = {
    "lofi_night_drive": {
        "id": "lofi_night_drive",
        "genre": "lo-fi night drive",
        "category": "trend_lofi_night_drive",
        "suno_style": "lo-fi hip hop, night city drive, instrumental, mellow, no vocals, 78 BPM",
        "suno_prompt": (
            "lo-fi hip hop instrumental, night city highway POV, soft vinyl crackle, "
            "mellow electric piano, warm sub bass, 78 BPM, seamless loop, no drums clutter, no vocals"
        ),
        "mood": ["calm", "melancholic", "urban"],
        "bpm_range": [72, 88],
        "no_vocals": True,
        "target_channels": ["trend_drive_mv"],
    },
    "cinematic_rain_drive": {
        "id": "cinematic_rain_drive",
        "genre": "cinematic rain drive",
        "category": "trend_cinematic_rain_drive",
        "suno_style": "cinematic ambient, rainy city drive, instrumental, atmospheric pads, no vocals, 75 BPM",
        "suno_prompt": (
            "cinematic ambient instrumental, rainy windshield night drive, soft rain texture, "
            "distant traffic hum, gentle piano and pads, 75 BPM, emotional but calm, no vocals"
        ),
        "mood": ["melancholic", "atmospheric", "intimate"],
        "bpm_range": [68, 82],
        "no_vocals": True,
        "target_channels": ["trend_drive_mv", "stateverge_sleep"],
    },
    "phonk_highway": {
        "id": "phonk_highway",
        "genre": "phonk highway",
        "category": "trend_phonk_highway",
        "suno_style": "phonk, drift phonk, cowbell, dark bass, instrumental, no vocals, 140 BPM",
        "suno_prompt": (
            "dark phonk instrumental, night highway drive energy, cowbell hook, distorted 808 bass, "
            "aggressive but controlled, 140 BPM, no vocals, car POV vibe"
        ),
        "mood": ["dark", "energetic", "nocturnal"],
        "bpm_range": [130, 150],
        "no_vocals": True,
        "target_channels": ["trend_drive_mv"],
    },
    "sleep_rain_piano": {
        "id": "sleep_rain_piano",
        "genre": "sleep rain piano",
        "category": "sleep_rain_piano",
        "suno_style": "soft felt piano, rain ambience, sleep instrumental, no vocals, 52 BPM",
        "suno_prompt": (
            "soft felt piano instrumental, gentle rain on window, deep reverb, minimal melody, "
            "52 BPM, no percussion, no vocals, sleep and relaxation"
        ),
        "mood": ["calm", "sleepy", "gentle"],
        "bpm_range": [45, 62],
        "no_vocals": True,
        "target_channels": ["stateverge_sleep"],
    },
    "pd_study_classical": {
        "id": "pd_study_classical",
        "genre": "classical study piano",
        "category": "pd_study_classical",
        "suno_style": "classical piano, baroque calm, study instrumental, no vocals, 70 BPM",
        "suno_prompt": (
            "calm classical piano instrumental, baroque-inspired harmony, gentle dynamics, "
            "study and concentration mood, 70 BPM, no vocals, public domain feel"
        ),
        "mood": ["focused", "elegant", "calm"],
        "bpm_range": [60, 80],
        "no_vocals": True,
        "target_channels": ["stateverge_public_domain_classic"],
    },
    "zh_rainy_drive": {
        "id": "zh_rainy_drive",
        "genre": "国语雨夜开车",
        "category": "zh_rainy_drive",
        "suno_style": "Mandarin ballad, rainy night, emotional, cinematic, 72 BPM",
        "suno_prompt": (
            "国语抒情慢歌, 雨夜城市, 钢琴与弦乐, 温柔男声或女声, 思念与陪伴主题, 72 BPM, 电影感"
        ),
        "mood": ["nostalgic", "tender", "rainy"],
        "bpm_range": [68, 85],
        "no_vocals": False,
        "target_channels": ["stateverge_music_zh"],
    },
    "en_healing_drive": {
        "id": "en_healing_drive",
        "genre": "healing quiet song",
        "category": "en_healing_drive",
        "suno_style": "Christian pop ballad, calm, hopeful, soft vocals, 68 BPM",
        "suno_prompt": (
            "gentle Christian pop ballad, quiet hope theme, soft female vocal, piano-led, "
            "NYC night calm energy, 68 BPM, emotional but peaceful"
        ),
        "mood": ["hopeful", "gentle", "spiritual"],
        "bpm_range": [58, 75],
        "no_vocals": False,
        "target_channels": ["stateverge_music"],
    },
}


def _merge_tags(base: list[str], channel_tags: list[str], niche_titles: list[str]) -> list[str]:
    """Merge channel tag pool; ignore competitor proper nouns from titles."""
    stop = {"with", "music", "hours", "hour", "study", "relax", "the", "and", "for", "your", "me"}
    extra: list[str] = []
    for t in niche_titles[:2]:
        for word in t.replace("·", " ").replace("|", " ").split():
            w = word.strip("#,")
            if len(w) > 4 and w.lower() not in stop and w.lower() not in {x.lower() for x in base}:
                if w.isascii() and w[0].isupper() and w[1:].islower():
                    continue  # skip probable artist names
                extra.append(w[:32])
    merged = list(dict.fromkeys([*channel_tags[:10], *base, *extra[:3]]))
    return merged[:15]


def _channel_title_templates(
    niche: str,
    spec: dict[str, Any],
    channel_rec: dict[str, Any],
    routing_ch: dict[str, Any],
) -> list[str]:
    """Professional templates from channel title_style; trends inform tags/scores only."""
    style_tpl = str(routing_ch.get("title_style") or "")
    genre = str(spec.get("genre") or niche).title()
    defaults: list[str] = []

    if niche == "zh_rainy_drive":
        defaults = [
            "「{song_title}」· 雨夜窗边 · 国语情歌 · {artist} · 原创MV",
            "「{song_title}」· 深夜城市 · 华语原创 · {artist} · NYC电影感",
            "「{song_title}」· 开车路上 · 治愈国语 · {artist} · 原创MV",
        ]
    elif niche == "en_healing_drive":
        defaults = [
            '"{song_title}" · {artist} · Quiet Song for Rest · Healing Music',
            '"{song_title}" · {artist} · Calm Night · Hopeful Song',
        ]
    elif niche == "sleep_rain_piano":
        defaults = [
            "{duration} Soft Piano & Rain · Deep Sleep & Relaxation",
            "Rain on Window · Felt Piano · Fall Asleep Fast",
            "Gentle Rain & Piano · Calm Night · Sleep Music",
        ]
    elif niche == "pd_study_classical":
        defaults = [
            "{composition} | Classical Piano | NYC Skyline | Study & Relax · 4K",
            "Calm Baroque Piano · Focus & Study · Public Domain · 4K",
        ]
    elif niche == "phonk_highway":
        defaults = [
            "Night Highway Phonk · Drift Mix · Instrumental · 4K POV",
            "Dark Phonk Drive · Cowbell & 808 · Night Ride · Instrumental",
        ]
    elif niche == "lofi_night_drive":
        defaults = [
            "Lo-Fi Night Drive · Chill Beats · {duration} Highway POV",
            "Calm City Drive · Lo-Fi Beats · Instrumental · 4K",
        ]
    else:
        defaults = [
            f"{{duration}} {genre} · Rain & Piano · Study & Sleep",
            f"{genre} · Night Highway POV · Instrumental · 4K",
            f"{genre} · Calm Windshield View · Ambient · Instrumental",
        ]

    if style_tpl and "{" in style_tpl and niche not in ("zh_rainy_drive", "en_healing_drive"):
        try:
            defaults.insert(
                0,
                style_tpl.format(
                    song_title="{song_title}",
                    artist="James-SV",
                    scene="Night Drive",
                    composition="Calm Nocturne",
                    hook="Focus & Drive",
                    genre=genre,
                ),
            )
        except KeyError:
            pass

    out: list[str] = []
    seen: set[str] = set()
    for tpl in defaults:
        tpl = tpl.strip()
        if tpl and tpl not in seen:
            seen.add(tpl)
            out.append(tpl)
    return out[:5]


def brief_from_research(
    niche: str,
    *,
    channel_rec: dict[str, Any],
    research_report: dict[str, Any],
    defaults: dict[str, Any],
    channel_id: str = "",
) -> dict[str, Any] | None:
    spec = NICHE_BRIEF_SPECS.get(niche)
    if not spec:
        return None

    niche_data = (research_report.get("niche_scores") or {}).get(niche) or {}
    routing = load_yaml(ROUTING_CONFIG)
    ch_cfg: dict[str, Any] = {}
    for _cid, _ch in (routing.get("channels") or {}).items():
        if niche in (_ch.get("niches") or []):
            ch_cfg = _ch
            if channel_id and _cid == channel_id:
                break

    mv_templates = _channel_title_templates(niche, spec, channel_rec, ch_cfg)

    tags = _merge_tags(
        spec.get("youtube_tags") or [],
        channel_rec.get("tag_pool") or [],
        niche_data.get("top_titles") or [],
    )

    brief: dict[str, Any] = {
        **spec,
        "title": mv_templates[0][:80],
        "mv_title_templates": mv_templates[:5],
        "youtube_tags": tags,
        "target": int(defaults.get("target") or 4),
        "n_songs": int(defaults.get("n_songs") or 2),
        "wait_sec": int(defaults.get("wait_sec") or 130),
        "model": str(defaults.get("model") or "chirp-fenix"),
        "research_source": {
            "report_id": research_report.get("report_id"),
            "generated_at": research_report.get("generated_at"),
            "sample_count": niche_data.get("sample_count"),
            "avg_score": niche_data.get("avg_score"),
            "top_competitor_titles": (niche_data.get("top_titles") or [])[:5],
        },
        "publish_channels": spec.get("target_channels") or [],
    }
    return brief


def apply_research_to_briefs(
    report: dict[str, Any] | None = None,
    *,
    min_avg_score: float = 1.0,
    write_repo: bool = True,
    write_hdd: bool = True,
) -> dict[str, Any]:
    ensure_trend_drive_dirs()
    paths = trend_drive_paths()
    research_cfg = load_yaml(RESEARCH_CONFIG)
    routing = load_yaml(ROUTING_CONFIG)
    defaults = research_cfg.get("brief_defaults") or {}

    if report is None:
        latest = paths["research"] / "latest_research.json"
        if not latest.is_file():
            raise FileNotFoundError(f"No research report — run research first: {latest}")
        report = json.loads(latest.read_text(encoding="utf-8"))

    channel_recs = report.get("channel_recommendations") or {}
    written: dict[str, list[str]] = {}
    briefs_by_channel: dict[str, list[dict]] = {}

    for ch_id, ch_rec in channel_recs.items():
        if ch_rec.get("status") != "ready":
            continue
        ch_cfg = (routing.get("channels") or {}).get(ch_id) or {}
        niches = ch_cfg.get("niches") or []
        for niche in niches:
            niche_score = ((report.get("niche_scores") or {}).get(niche) or {}).get("avg_score") or 0
            if niche_score < min_avg_score:
                continue
            brief = brief_from_research(
                niche,
                channel_rec=ch_rec,
                research_report=report,
                defaults=defaults,
                channel_id=ch_id,
            )
            if not brief:
                continue
            brief["primary_channel"] = ch_id
            briefs_by_channel.setdefault(ch_id, []).append(brief)

            fname = f"{brief['id']}.json"
            payloads: list[tuple[Path, dict]] = []

            if ch_id == "trend_drive_mv":
                if write_repo:
                    payloads.append((REPO_STYLE_BRIEFS / fname, brief))
                if write_hdd:
                    payloads.append((paths["style_briefs"] / fname, brief))
            else:
                ch_out = paths["research"] / "channel_briefs" / ch_id
                ch_out.mkdir(parents=True, exist_ok=True)
                payloads.append((ch_out / fname, brief))

            for out_path, data in payloads:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                written.setdefault(ch_id, []).append(str(out_path))

    manifest = {
        "applied_at": datetime.now(timezone.utc).isoformat(),
        "report_id": report.get("report_id"),
        "channels_updated": list(written.keys()),
        "files": written,
        "briefs_by_channel": {k: [b["id"] for b in v] for k, v in briefs_by_channel.items()},
    }
    manifest_path = paths["research"] / "latest_briefs_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["_path"] = str(manifest_path)
    return manifest
