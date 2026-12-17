#!/usr/bin/env python3
"""Bootstrap Public Domain Classic MV pipeline (clone 国语 burn-in stack)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ZH_SRC = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto")
DEST = Path("/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto")

PD_CONFIG: dict = {
    "channel_brand": "StateVerge Public Domain Classic",
    "channel_name": "StateVerge Public Domain Classic",
    "channel_tagline": "Public Domain Classics Reimagined · NYC Cinematic Music",
    "youtube_channel_title": "StateVerge Public Domain Classic",
    "youtube_channel_id": "UCPMR3ZdvTRb0BcJBTH1Olzg",
    "title_style_json": str(DEST / "config" / "music_title_style.json"),
    "watermark_text": "StateVerge",
    "project_root": str(DEST),
    "content_class": "public_domain_cover",
    "audio_input_dir": "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/07_public_domain",
    "audio_input_dir_fallback": "/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic",
    "output_dir": "/Volumes/SV_CACHE/renders/stateverge_public_domain_classic_mvs",
    "stateverge_repo": str(REPO),
    "album_catalog_json": str(REPO / "scripts/suno/stateverge_public_domain_classic_catalog.json"),
    "channel_profile_json": str(REPO / "config/stateverge_public_domain_classic_channel_profile.json"),
    "publish_schedule_json": str(REPO / "config/stateverge_public_domain_classic_publish_schedule.json"),
    "youtube_token": str(REPO / "data/youtube/token_public_domain_classic.json"),
    "youtube_upload_script": str(REPO / "scripts/nyc_auto/youtube_upload_direct_public_domain_classic.py"),
    "youtube_client_secrets": str(REPO / ".secrets/youtube/client_secrets.json"),
    "default_privacy": "public",
    "daily_publish_count": 1,
    "daily_publish_schedule_local": ["20:00"],
    "mv_per_slot": 1,
    "lookahead_days": 2,
    "idle_load_max": 3.0,
    "prerender_max_per_run": 2,
    "target_width": 1920,
    "target_height": 1080,
    "target_fps": 30,
    "whisper_language": "en",
    "whisper_model_size": "medium",
    "lyrics_source": "asr",
    "lyrics_optional": True,
    "align_min_similarity": 0.32,
    "subtitle_max_chars_per_cue": 48,
    "subtitle_font_size": 46,
    "subtitle_font_family": "Montserrat",
    "subtitle_lines_per_cue": 2,
    "title_font_size": 92,
    "title_card_seconds": 10,
    "title_card_include_artist": False,
    "opening_inspiration_above_title": True,
    "inspiration_enabled": True,
    "inspiration_use_openai": False,
    "inspiration_font_size": 54,
    "inspiration_hold_seconds": 5.0,
    "lyrics_lead_in_seconds": 8,
    "lyrics_tail_pad_seconds": 6,
    "watermark_png": str(REPO / "assets/branding/stateverge_watermark_sv/transparent_png/sv_watermark_transparent.png"),
    "watermark_position": "bottom_right",
    "watermark_opacity": 0.82,
    "watermark_scale": 1.0,
    "language": "en",
    "subtitle_language": "en",
    "video_source_dirs": [
        {"path": "/Volumes/SV_CACHE/ferry", "root_only": True, "priority_boost": 3},
    ],
    "forbidden_footage_roots": [
        "/Volumes/SV_CACHE/renders/stateverge_public_domain_classic_mvs",
    ],
    "exclude_published_mv_footage": True,
    "exclude_driving_footage": True,
}


def _ignore(_path: str, names: list[str]) -> set[str]:
    return {n for n in names if n in {".DS_Store", "__pycache__", "work", "logs", "ledger"}}


def _patch_subtitles_font(dest: Path) -> None:
    path = dest / "stateverge_music" / "subtitles.py"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    text = text.replace("PingFang SC", "Montserrat")
    path.write_text(text, encoding="utf-8")


def _patch_install_labels(dest: Path) -> None:
    repl = [
        ('LABEL = "com.stateverge.music_zh_mv.autopublish"', 'LABEL = "com.stateverge.pd_classic_mv.autopublish"'),
        ('com.stateverge.music_zh_mv.idle_prerender"', 'com.stateverge.pd_classic_mv.idle_prerender"'),
        ("music_zh_mv", "pd_classic_mv"),
        ("STATEVERGE_MUSIC_ZH_DAILY_BATCH", "STATEVERGE_PD_CLASSIC_DAILY_BATCH"),
        ("zh_daily_publish_", "pd_daily_publish_"),
        ("zh_idle_prerender_", "pd_idle_prerender_"),
        ("music_zh_mv_publish", "pd_classic_mv_publish"),
        ("music_zh_mv_daily_publish.sh", "pd_classic_mv_daily_publish.sh"),
        ("music_zh_mv_idle_prerender.sh", "pd_classic_mv_idle_prerender.sh"),
    ]
    for name in ("install_music_mv_schedule.py", "install_music_mv_idle_prerender.py", "install_launch_runners.py"):
        p = dest / name
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        for old, new in repl:
            text = text.replace(old, new)
        text = text.replace(str(ZH_SRC), str(dest))
        p.write_text(text, encoding="utf-8")


def _sync_repo_modules(dest: Path) -> None:
    pkg = dest / "stateverge_music"
    mapping = {
        REPO / "scripts/music_pd/pipeline_artist.py": pkg / "artist.py",
        REPO / "scripts/music_pd/pipeline_titles.py": pkg / "titles.py",
        REPO / "scripts/music_pd/pipeline_metadata_gen.py": pkg / "metadata_gen.py",
        REPO / "scripts/music_pd/inspiration.py": pkg / "inspiration.py",
        REPO / "scripts/music_pd/lyrics_build.py": pkg / "lyrics_build.py",
        REPO / "config/music_pd_title_style.json": dest / "config" / "music_title_style.json",
    }
    zh_lyrics = REPO / "scripts" / "music_zh" / "lyrics_modules"
    for name in ("align.py", "lyrics_catalog.py", "subtitles_qc.py", "transcribe.py"):
        src = zh_lyrics / name
        if src.is_file():
            mapping[src] = pkg / name
    wm = REPO / "scripts" / "music_mv" / "watermark_for_pipeline.py"
    if wm.is_file():
        mapping[wm] = pkg / "watermark.py"
    footage = REPO / "scripts" / "music_zh" / "stateverge_music_footage.py"
    if footage.is_file():
        mapping[footage] = pkg / "footage.py"
    for src, dst in mapping.items():
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def bootstrap_mv_pipeline(*, force: bool = False) -> Path:
    if not ZH_SRC.is_dir():
        raise SystemExit(f"国语 MV 管线不存在，无法克隆: {ZH_SRC}")

    pkg = DEST / "stateverge_music"
    if force and pkg.is_dir():
        shutil.rmtree(pkg)
    if not pkg.is_dir():
        shutil.copytree(ZH_SRC / "stateverge_music", pkg, ignore=_ignore)

    for name in ("run_mv_pipeline.py", "install_music_mv_schedule.py", "install_music_mv_idle_prerender.py", "install_launch_runners.py"):
        src = ZH_SRC / name
        dst = DEST / name
        if src.is_file():
            shutil.copy2(src, dst)
            if name == "run_mv_pipeline.py":
                text = dst.read_text(encoding="utf-8")
                text = text.replace("StateVerge Music", "StateVerge Public Domain Classic")
                dst.write_text(text, encoding="utf-8")

    for sub in ("ledger", "work", "logs", "buffer", "config"):
        (DEST / sub).mkdir(parents=True, exist_ok=True)

    cfg_path = DEST / "config.json"
    merged = dict(PD_CONFIG)
    if cfg_path.is_file() and not force:
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
        for k in ("youtube_channel_id", "youtube_channel_title", "daily_publish_count", "daily_publish_schedule_local"):
            if existing.get(k) is not None:
                merged[k] = existing[k]
    cfg_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    _sync_repo_modules(DEST)
    _patch_subtitles_font(DEST)
    _patch_install_labels(DEST)

    readme = f"""# StateVerge Public Domain Classic — MV Auto Publish

烧制逻辑与 **国语 MV 管线** 一致：
- 开场：中间大字歌名 + 上方鸡汤文（10s）
- 中段：居中鸡汤文轮换（20–30s）
- 底部：歌词（有 vocals 时 ASR；纯器乐跳过）
- SV 水印右下角

```bash
cd {DEST}
python3 run_mv_pipeline.py --limit 1 --upload
python3 run_mv_pipeline.py --refresh-post   # 仅重烧字幕
```
"""
    (DEST / "README.md").write_text(readme, encoding="utf-8")
    print(f"OK: MV pipeline → {DEST}/stateverge_music")
    return DEST


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    parsed = ap.parse_args()
    bootstrap_mv_pipeline(force=parsed.force)
