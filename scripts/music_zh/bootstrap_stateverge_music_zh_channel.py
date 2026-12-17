#!/usr/bin/env python3
"""Bootstrap StateVerge Music 国语 — clone EN MV autopublish ops model."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto")
DEST = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto")

ZH_CONFIG = {
    "channel_brand": "StateVerge Music 国语",
    "channel_name": "StateVerge Music 国语",
    "youtube_channel_title": "StateVerge Music 国语",
    "youtube_channel_id": "UCeeXHRwdNaw59TPkNSrMGKQ",
    "channel_tagline": "原创华语情歌 · NYC 电影感 MV · James-SV / Fiona-SV",
    "title_style_json": "/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/config/music_title_style.json",
    "watermark_text": "StateVerge",
    "project_root": "/Volumes/SV_CACHE/stateverge_music_zh_channel_auto",
    "audio_batch_version": "v3_zh",
    "audio_input_dir": "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh",
    "audio_input_dir_fallback": "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh",
    "channel_promise": "/Users/ziweizhang/StateVerge/config/stateverge_music_zh_channel_promise.yaml",
    "package_cache_dir": "/Volumes/SV_CACHE/stateverge_music_v3_zh_cache/packages",
    "video_source_dirs": [
        {"path": "/Volumes/SV_CACHE/ferry", "root_only": True, "priority_boost": 3},
    ],
    "forbidden_footage_roots": [
        "/Volumes/SV_CACHE/renders/stateverge_music_mvs_v3_zh",
        "/Volumes/SV_CACHE/renders/stateverge_music_mvs_v2",
        "/Volumes/SV_CACHE/renders/stateverge_music_mvs",
        "/Volumes/SV_TRANSFER/publish_pack/music_zh_uploads"
    ],
    "exclude_published_mv_footage": True,
    "exclude_driving_footage": True,
    "output_dir": "/Volumes/SV_CACHE/renders/stateverge_music_mvs_v3_zh",
    "stateverge_repo": "/Users/ziweizhang/StateVerge",
    "album_catalog_json": "/Users/ziweizhang/StateVerge/scripts/suno/stateverge_music_v3_zh_catalog.json",
    "channel_profile_json": "/Users/ziweizhang/StateVerge/config/stateverge_music_zh_channel_profile.json",
    "published_index_paths": [
        "/Volumes/StateVerge/05_INDEX/published_assets_zh_music.jsonl",
        "/Volumes/SV_TRANSFER/publish_pack/music_zh_uploads",
    ],
    "youtube_token": "/Users/ziweizhang/StateVerge/data/youtube/token_music_zh.json",
    "youtube_upload_script": "/Users/ziweizhang/StateVerge/scripts/nyc_auto/youtube_upload_direct_music_zh.py",
    "youtube_rebrand_script": "/Users/ziweizhang/StateVerge/scripts/nyc_auto/rebrand_music_zh_channel.py",
    "youtube_channel_art_script": "/Users/ziweizhang/StateVerge/scripts/nyc_auto/set_music_zh_channel_art.py",
    "youtube_client_secrets": "/Users/ziweizhang/StateVerge/.secrets/youtube/client_secrets.json",
    "default_privacy": "public",
    "daily_publish_count": 1,
    "daily_publish_schedule_local": ["19:00"],
    "mv_per_slot": 1,
    "lookahead_days": 2,
    "idle_load_max": 3.0,
    "idle_check_interval_sec": 3600,
    "prerender_max_per_run": 2,
    "prerender_max_idle_session": 5,
    "target_width": 1920,
    "target_height": 1080,
    "target_fps": 30,
    "whisper_language": "zh",
    "whisper_model_size": "medium",
    "lyrics_source": "align",
    "align_min_similarity": 0.38,
    "align_max_failed_tail_words": 48,
    "lyrics_qc_min_cues": 8,
    "lyrics_qc_min_coverage_ratio": 0.55,
    "lyrics_qc_junk_lead_seconds": 50,
    "asr_use_word_timestamps": True,
    "asr_max_words_per_cue": 8,
    "subtitle_max_chars_per_cue": 42,
    "subtitle_font_size": 48,
    "subtitle_font_family": "PingFang SC",
    "subtitle_lines_per_cue": 2,
    "title_font_size": 88,
    "title_card_seconds": 10,
    "inspiration_enabled": True,
    "inspiration_use_openai": False,
    "inspiration_cache_dir": "/Volumes/SV_CACHE/stateverge_music_v3_zh_cache",
    "inspiration_font_size": 52,
    "inspiration_hold_seconds": 5.0,
    "opening_inspiration_above_title": True,
    "lyrics_lead_in_seconds": 8,
    "lyrics_tail_pad_seconds": 6,
    "lyrics_seconds_per_line": 3.6,
    "lyrics_min_cue_seconds": 2.8,
    "lyrics_max_cue_seconds": 7.5,
    "watermark_png": "/Users/ziweizhang/StateVerge/assets/branding/stateverge_watermark_sv/transparent_png/sv_watermark_transparent.png",
    "watermark_position": "bottom_right",
    "watermark_opacity": 0.82,
    "watermark_scale": 1.0,
    "prefer_catalog_title": True,
    "language": "zh",
    "artists": {"james_sv": "James-SV", "fiona_sv": "Fiona-SV"},
}


def _ignore(path: str, names: list[str]) -> set[str]:
    skip = {".DS_Store", "__pycache__", "work", "logs"}
    if path.endswith("ledger"):
        return set(names)
    return {n for n in names if n in skip}


def _sync_watermark(dest: Path) -> None:
    src = REPO / "scripts" / "music_mv" / "watermark_for_pipeline.py"
    dst = dest / "stateverge_music" / "watermark.py"
    if src.is_file():
        shutil.copy2(src, dst)


def _sync_footage_guard(dest: Path) -> None:
    src = REPO / "scripts" / "music_zh" / "stateverge_music_footage.py"
    dst = dest / "stateverge_music" / "footage.py"
    if src.is_file():
        shutil.copy2(src, dst)


def _sync_title_style(dest: Path) -> None:
    src = REPO / "config" / "music_zh_title_style.json"
    dst = dest / "config" / "music_title_style.json"
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _sync_pipeline_modules(dest: Path) -> None:
    mapping = {
        REPO / "scripts" / "music_zh" / "pipeline_titles.py": dest / "stateverge_music" / "titles.py",
        REPO / "scripts" / "music_zh" / "pipeline_metadata_gen.py": dest / "stateverge_music" / "metadata_gen.py",
    }
    for src, dst in mapping.items():
        if src.is_file():
            shutil.copy2(src, dst)


def _sync_lyrics_modules(dest: Path) -> None:
    src_dir = REPO / "scripts" / "music_zh" / "lyrics_modules"
    dst_dir = dest / "stateverge_music"
    for name in ("align.py", "lyrics_build.py", "lyrics_catalog.py", "subtitles_qc.py", "transcribe.py"):
        src = src_dir / name
        if src.is_file():
            shutil.copy2(src, dst_dir / name)


def _patch_pipeline_lyrics_align(dest: Path) -> None:
    """Use catalog forced-align lyrics builder with ASR fallback."""
    path = dest / "stateverge_music" / "pipeline.py"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    if "build_lyrics_srt" in text:
        return
    text = text.replace(
        "from stateverge_music.transcribe import transcribe_to_srt\n",
        "from stateverge_music.lyrics_build import build_lyrics_srt\n",
    )
    new_block = """            video_dur = probe_duration(composed)
            ok_lyrics, lyrics_mode = build_lyrics_srt(
                audio_path=audio_path,
                srt_path=srt_path,
                catalog_lyrics=lyrics_text,
                audio_duration=video_dur,
                log=log,
            )
            if not ok_lyrics:
                upsert_entry(key, {"state": "failed", "error": "lyrics_build_failed"})
                return {"ok": False, "error": "lyrics_build_failed", "audio_key": key, "log": log}
            upsert_entry(key, {"lyrics_source": lyrics_mode})"""
    for old in (
        """            prompt = ""
            if not transcribe_to_srt(audio_path, srt_path, initial_prompt=prompt, log=log):
                upsert_entry(key, {"state": "failed", "error": "asr_transcribe_failed"})
                return {"ok": False, "error": "asr_transcribe_failed", "audio_key": key, "log": log}
            upsert_entry(key, {"lyrics_source": "asr"})""",
        """            prompt = f"《{public_title}》。华语流行情歌，中文歌词，普通话演唱。"
            if not transcribe_to_srt(audio_path, srt_path, initial_prompt=prompt, log=log):
                upsert_entry(key, {"state": "failed", "error": "asr_transcribe_failed"})
                return {"ok": False, "error": "asr_transcribe_failed", "audio_key": key, "log": log}
            upsert_entry(key, {"lyrics_source": "asr"})""",
    ):
        text = text.replace(old, new_block)
    path.write_text(text, encoding="utf-8")


def _patch_pipeline_asr_only(dest: Path, *, lang: str = "zh") -> None:
    _sync_lyrics_modules(dest)
    _patch_pipeline_lyrics_align(dest)
    return
    """Lyrics subtitles: Whisper ASR only (no catalog timing)."""
    path = dest / "stateverge_music" / "pipeline.py"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    if lang == "zh":
        text = text.replace(
            'from stateverge_music.lyrics import write_catalog_lyrics_srt\n', ""
        )
        old = """            video_dur = probe_duration(composed)
            lyrics_mode = str(cfg.get("lyrics_source") or "catalog").lower()
            got_srt = False
            if lyrics_mode in ("catalog", "album", "album_catalog") and lyrics_text.strip():
                got_srt = write_catalog_lyrics_srt(
                    lyrics_text,
                    srt_path,
                    duration_sec=video_dur,
                    log=log,
                )
                if got_srt:
                    upsert_entry(key, {"lyrics_source": "catalog"})
            if not got_srt:
                prompt = f"《{public_title}》。{lyrics_text[:120]}。华语流行情歌，中文歌词，普通话演唱。"
                if not transcribe_to_srt(audio_path, srt_path, initial_prompt=prompt, log=log):
                    upsert_entry(key, {"state": "failed", "error": "asr_transcribe_failed"})
                    return {"ok": False, "error": "asr_transcribe_failed", "audio_key": key, "log": log}
                upsert_entry(key, {"lyrics_source": "asr"})
        else:
            video_dur = probe_duration(composed)"""
        new = """            prompt = f"《{public_title}》。华语流行情歌，中文歌词，普通话演唱。"
            if not transcribe_to_srt(audio_path, srt_path, initial_prompt=prompt, log=log):
                upsert_entry(key, {"state": "failed", "error": "asr_transcribe_failed"})
                return {"ok": False, "error": "asr_transcribe_failed", "audio_key": key, "log": log}
            upsert_entry(key, {"lyrics_source": "asr"})
        video_dur = probe_duration(composed)"""
        text = text.replace(old, new)
    else:
        text = text.replace(
            'prompt = f"{song_title}. {lyrics_text[:160]}. English inspirational worship vocal song."',
            'prompt = f"{public_title}. English inspirational worship vocal song."',
        )
    path.write_text(text, encoding="utf-8")


def _patch_subtitles_nyc_cinematic(dest: Path) -> None:
    """Align ASS styles with NYC long-channel / music_v2_zh cinematic look."""
    path = dest / "stateverge_music" / "subtitles.py"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    replacements = [
        ("Helvetica Neue", "PingFang SC"),
        (
            "Style: OpeningTitle,PingFang SC,{title_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,6,2,5,60,60,0,1",
            "Style: OpeningTitle,PingFang SC,{title_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1",
        ),
        (
            "Style: InspirationCenter,PingFang SC,{inspiration_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,4,0,5,80,80,0,1",
            "Style: InspirationCenter,PingFang SC,{inspiration_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,4,0,5,80,80,0,1",
        ),
        (
            "Style: LyricsBottom,PingFang SC,{lyrics_font_size},&H00FFFFFF,&H000000FF,&H00101010,&H64000000,0,0,0,0,100,100,0,0,1,2,1,2,80,80,72,1",
            "Style: LyricsBottom,PingFang SC,{lyrics_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,72,1",
        ),
        (
            "Style: Default,PingFang SC,{lyrics_font_size},&H00FFFFFF,&H000000FF,&H00101010,&H64000000,0,0,0,0,100,100,0,0,1,2,1,2,80,80,72,1",
            "Style: Default,PingFang SC,{lyrics_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,72,1",
        ),
        (
            "Style: Title,PingFang SC,{title_font_size},&H00FFFFFF,&H000000FF,&H00101010,&H64000000,-1,0,0,0,100,100,0,0,1,3,2,5,80,80,0,1",
            "Style: Title,PingFang SC,{title_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1",
        ),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


def _patch_file(path: Path, replacements: list[tuple[str, str]]) -> None:
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    for old, new in replacements:
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


def _write_inspiration_zh(dest: Path) -> None:
    path = dest / "stateverge_music" / "inspiration.py"
    path.write_text(
        '''"""国语 MV 中间金句 — 优先读取 V3 中文曲库 package quotes。"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config


def _package_quotes(audio_path: Path, song_title: str) -> list[str]:
    cfg = load_config()
    pkg_dir = Path(str(cfg.get("package_cache_dir") or "")).expanduser()
    if not pkg_dir.is_dir():
        return []
    title = song_title.strip()
    for p in sorted(pkg_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        pt = str(data.get("title") or "").strip()
        if title and pt and (title in pt or pt in title):
            q = [str(x).strip() for x in (data.get("quotes") or []) if str(x).strip()]
            if q:
                return q
    return []


def build_inspiration(
    audio_path: Path,
    *,
    video_duration: float,
    artist_id: str,
    song_title: str = "",
    lyrics_text: str = "",
    album_folder: str = "",
    track_file: str = "",
    refresh: bool = False,
    log: list[str] | None = None,
) -> tuple[dict[str, Any] | None, list[Any]]:
    log = log or []
    _ = album_folder, track_file
    cfg = load_config()
    if not cfg.get("inspiration_enabled"):
        log.append("inspiration_disabled")
        return None, []

    quotes = _package_quotes(audio_path, song_title)
    if not quotes:
        repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge"))
        import sys
        if str(repo) not in sys.path:
            sys.path.insert(0, str(repo))
        from agents.music_v3_zh.quotes import pick_quotes

        seed = hash(f"{audio_path}|{song_title}") % (2**31)
        quotes = pick_quotes(count=22, seed=seed)

    hold = float(cfg.get("inspiration_hold_seconds") or 5.0)
    skip_start = float(cfg.get("title_card_seconds") or 10) + 2.0
    skip_end = 8.0
    rng = random.Random(seed if (seed := hash(str(audio_path))) else 0)
    cues: list[Any] = []
    t = skip_start
    for q in quotes:
        if t >= video_duration - skip_end:
            break
        from agents.encouragement_subtitles import SubtitleCue

        end = min(t + hold, video_duration - skip_end)
        if end > t + 0.2:
            cues.append(SubtitleCue(start=t, end=end, text=q))
        t += rng.uniform(20.0, 30.0)

    payload = {"source": "v3_zh_quotes", "count": len(cues), "refresh": refresh}
    log.append(f"inspiration_cues={len(cues)} source=v3_zh_quotes")
    return payload, cues
''',
        encoding="utf-8",
    )


def _write_metadata_zh(dest: Path) -> None:
    """Legacy hook — metadata_gen.py is synced from scripts/music_zh/pipeline_metadata_gen.py."""
    _sync_pipeline_modules(dest)


def bootstrap(*, force: bool = False) -> Path:
    if not SRC.is_dir():
        raise SystemExit(f"EN pipeline missing: {SRC}")
    if DEST.exists() and not force:
        print(f"exists: {DEST} (use --force to refresh code from EN template)")
    else:
        if DEST.exists():
            shutil.rmtree(DEST)
        shutil.copytree(SRC, DEST, ignore=_ignore)
        (DEST / "ledger").mkdir(parents=True, exist_ok=True)
        (DEST / "work").mkdir(parents=True, exist_ok=True)
        (DEST / "logs").mkdir(parents=True, exist_ok=True)

    (DEST / "config.json").write_text(
        json.dumps(ZH_CONFIG, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    _patch_subtitles_nyc_cinematic(DEST)
    _sync_lyrics_modules(DEST)
    _patch_pipeline_lyrics_align(DEST)
    _sync_watermark(DEST)
    _sync_footage_guard(DEST)
    _sync_title_style(DEST)
    _write_inspiration_zh(DEST)
    _write_metadata_zh(DEST)

    _patch_file(
        DEST / "install_music_mv_schedule.py",
        [
            ('LABEL = "com.stateverge.music_mv.autopublish"', 'LABEL = "com.stateverge.music_zh_mv.autopublish"'),
            ('/logs/music_mv"', '/logs/music_zh_mv"'),
            ("launchd_music_mv_stdout", "launchd_music_zh_mv_stdout"),
            ("launchd_music_mv_stderr", "launchd_music_zh_mv_stderr"),
            ("STATEVERGE_MUSIC_DAILY_BATCH", "STATEVERGE_MUSIC_ZH_DAILY_BATCH"),
        ],
    )
    _patch_file(
        DEST / "install_music_mv_idle_prerender.py",
        [
            ('com.stateverge.music_mv.idle_prerender"', 'com.stateverge.music_zh_mv.idle_prerender"'),
            ("launchd_music_mv_idle", "launchd_music_zh_mv_idle"),
        ],
    )
    _patch_file(
        DEST / "install_launch_runners.py",
        [
            ('ROOT = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto")', f'ROOT = Path("{DEST}")'),
            ("music_mv_daily_publish.sh", "music_zh_mv_daily_publish.sh"),
            ("music_mv_idle_prerender.sh", "music_zh_mv_idle_prerender.sh"),
            ('(CONTROL / "logs" / "music_mv")', '(CONTROL / "logs" / "music_zh_mv")'),
            ("music_mv_publish", "music_zh_mv_publish"),
            ('"$LOG_DIR/daily_publish_', '"$LOG_DIR/zh_daily_publish_'),
            ('"$LOG_DIR/idle_prerender_', '"$LOG_DIR/zh_idle_prerender_'),
        ],
    )

    readme = f"""# StateVerge Music 国语 — Auto MV Publish

与 **StateVerge Music（英文）** 相同营运模式，独立频道、独立 token、独立 ledger。

| 字段 | 值 |
|------|-----|
| 频道 | StateVerge Music 国语 |
| Token | `~/StateVerge/data/youtube/token_music_zh.json` |
| 音频库 | `/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh` |
| Catalog | `~/StateVerge/scripts/suno/stateverge_music_v3_zh_catalog.json` |
| MV 输出 | `/Volumes/SV_CACHE/renders/stateverge_music_mvs_v3_zh` |
| 每日发布 | 1 首（`config/stateverge_music_zh_publish_schedule.json` → `apply_music_zh_publish_ramp.py`） |

## 首次授权（只需一次）

```bash
cd ~/StateVerge
python3 scripts/nyc_auto/youtube_auth_music_zh.py
```

## 安装定时发布 + 空闲预渲染

```bash
cd {DEST}
python3 install_music_mv_schedule.py --apply
python3 install_music_mv_idle_prerender.py --apply
```

## 手动发 1 首

```bash
cd {DEST}
python3 run_mv_pipeline.py --limit 1 --upload
```
"""
    (DEST / "README.md").write_text(readme, encoding="utf-8")
    auth_sh = DEST / "auth_youtube_music_zh.sh"
    auth_sh.write_text(
        f"""#!/bin/bash
set -euo pipefail
cd "{REPO}"
python3 scripts/nyc_auto/youtube_auth_music_zh.py "$@"
""",
        encoding="utf-8",
    )
    auth_sh.chmod(0o755)
    return DEST


def main() -> int:
    force = "--force" in sys.argv
    dest = bootstrap(force=force)
    print(json.dumps({"ok": True, "dest": str(dest), "config": str(dest / "config.json")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
