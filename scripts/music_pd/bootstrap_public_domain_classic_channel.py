#!/usr/bin/env python3
"""Bootstrap StateVerge Public Domain Classic channel pipeline on SV_CACHE."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHANNEL_JSON = REPO / "data" / "youtube" / "public_domain_classic_channel.json"
SCHEDULE = REPO / "config" / "stateverge_public_domain_classic_publish_schedule.json"
SERIES = REPO / "config" / "stateverge_public_domain_classic_v1.json"
MUSIC_AUTO = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto")
PIPELINE_ROOT = Path("/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto")


def bootstrap(*, force: bool = False) -> Path:
    ch = json.loads(CHANNEL_JSON.read_text(encoding="utf-8"))
    sched = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    series = json.loads(SERIES.read_text(encoding="utf-8"))

    PIPELINE_ROOT.mkdir(parents=True, exist_ok=True)
    for sub in ("logs", "runners", "buffer"):
        (PIPELINE_ROOT / sub).mkdir(parents=True, exist_ok=True)

    mv_out = Path(ch.get("mv_output_dir") or sched.get("mv_output_dir"))
    mv_out.mkdir(parents=True, exist_ok=True)

    cfg = {
        "channel_brand": ch["channel_brand"],
        "channel_name": ch["youtube_channel_title"],
        "youtube_channel_title": ch["youtube_channel_title"],
        "youtube_channel_id": ch.get("youtube_channel_id"),
        "content_class": "public_domain_cover",
        "project_root": str(PIPELINE_ROOT),
        "stateverge_repo": str(REPO),
        "audio_input_dir": series.get("audio_root") or ch.get("audio_root"),
        "audio_root_fallback": series.get("audio_root_fallback"),
        "output_dir": str(mv_out),
        "series_config": str(SERIES),
        "channel_json": str(CHANNEL_JSON),
        "publish_schedule_json": str(SCHEDULE),
        "youtube_token": str(REPO / ch["token_path"]),
        "youtube_upload_script": str(REPO / ch["upload_script"].replace("scripts/", "scripts/")),
        "default_privacy": ch.get("default_privacy", "public"),
        "daily_publish_count": int(sched.get("steady_state_per_day") or 1),
        "daily_publish_schedule_local": list(sched.get("daily_slots_local_et") or ["20:00"]),
        "singles_publish_enabled": True,
        "ai_disclosure_required": True,
        "public_domain_cover": True,
        "lookahead_days": 2,
        "mv_per_slot": 1,
    }

    cfg_path = PIPELINE_ROOT / "config.json"
    if cfg_path.is_file() and not force:
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
        for key in ("youtube_channel_id", "youtube_channel_title"):
            if existing.get(key):
                cfg[key] = existing[key]
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Seed runners from EN music pipeline (adapted by install script)
    src_install = MUSIC_AUTO / "install_music_mv_schedule.py"
    dst_install = PIPELINE_ROOT / "install_pd_classic_mv_schedule.py"
    if src_install.is_file():
        text = src_install.read_text(encoding="utf-8")
        text = text.replace("com.stateverge.music_mv.autopublish", "com.stateverge.pd_classic_mv.autopublish")
        text = text.replace("music_mv_daily_publish.sh", "pd_classic_mv_daily_publish.sh")
        text = text.replace('LABEL = "com.stateverge.music_mv.autopublish"', 'LABEL = "com.stateverge.pd_classic_mv.autopublish"')
        dst_install.write_text(text, encoding="utf-8")

    src_launch = MUSIC_AUTO / "install_launch_runners.py"
    if src_launch.is_file():
        text = src_launch.read_text(encoding="utf-8")
        text = text.replace("music_mv_daily_publish.sh", "pd_classic_mv_daily_publish.sh")
        text = text.replace("music_mv_publish", "pd_classic_mv_publish")
        text = text.replace("STATEVERGE_MUSIC_DAILY_BATCH", "STATEVERGE_PD_CLASSIC_DAILY_BATCH")
        (PIPELINE_ROOT / "install_launch_runners.py").write_text(text, encoding="utf-8")

    daily_sh = PIPELINE_ROOT / "run_daily_publish.sh"
    if (MUSIC_AUTO / "run_daily_publish.sh").is_file():
        text = (MUSIC_AUTO / "run_daily_publish.sh").read_text(encoding="utf-8")
        text = text.replace("stateverge_music_channel_auto", "stateverge_public_domain_classic_channel_auto")
        text = text.replace("music_mv_publish", "pd_classic_mv_publish")
        daily_sh.write_text(text, encoding="utf-8")
        daily_sh.chmod(0o755)

    print(f"OK: pipeline config → {cfg_path}")
    print(f"OK: MV output → {mv_out}")
    print("Next steps:")
    print("  1. Create YouTube channel: StateVerge Public Domain Classic")
    print("  2. python3 scripts/nyc_auto/youtube_auth_public_domain_classic.py")
    print("  3. python3 scripts/music_pd/apply_pd_classic_publish_ramp.py")
    print("  4. python3 scripts/music_pd/mv_pipeline_bootstrap.py")
    try:
        from mv_pipeline_bootstrap import bootstrap_mv_pipeline

        bootstrap_mv_pipeline(force=False)
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: MV pipeline bootstrap skipped: {exc}")
    return PIPELINE_ROOT


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--mv-pipeline", action="store_true", help="Also refresh MV burn-in pipeline from 国语 template")
    args = ap.parse_args()
    bootstrap(force=args.force)
    if args.mv_pipeline or args.force:
        from mv_pipeline_bootstrap import bootstrap_mv_pipeline

        bootstrap_mv_pipeline(force=args.force)
