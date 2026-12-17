"""YouTube music research orchestrator — research → briefs → all channel production.

Single operator for every music channel in music_channel_routing.yaml.
Uses repo-native render when SV_CACHE autopublish pipelines are missing.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT, load_config
from agents.music_channel import RenderOpts, render_batch, render_one
from agents.music_video_renderer import scan_music
from agents.trend_drive.brief_generator import apply_research_to_briefs
from agents.trend_drive.paths import CONFIG_PATH as TD_CONFIG, trend_drive_paths
from agents.trend_drive.style_brief import write_suno_prompts_file
from agents.trend_drive.youtube_research import run_research

ROUTING_CONFIG = CODE_ROOT / "config" / "trend_drive" / "music_channel_routing.yaml"
SAFE_MODE_FLAG = Path.home() / "StateVerge_Control_Center" / "logs" / "STATEVERGE_SAFE_MODE.flag"
EN_CONFIG = CODE_ROOT / "config" / "music_channel_config.yaml"
ZH_CONFIG = CODE_ROOT / "config" / "stateverge_music_v3_zh.json"

SV_CACHE_PIPELINES: dict[str, Path] = {
    "stateverge_music": Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/run_mv_pipeline.py"),
    "stateverge_music_zh": Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/run_mv_pipeline.py"),
    "stateverge_public_domain_classic": Path(
        "/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto/run_mv_pipeline.py"
    ),
}

SLEEP_AUDIO_DIRS = [
    Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/02_ambient_deep_focus"),
    Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2/en_supp_sleep"),
]


def _load_routing() -> dict[str, Any]:
    import yaml

    return yaml.safe_load(ROUTING_CONFIG.read_text(encoding="utf-8")) or {}


def list_music_channels() -> list[str]:
    return list((_load_routing().get("channels") or {}).keys())


def _disk_free_pct(mount: Path) -> float | None:
    if not mount.is_dir():
        return None
    try:
        usage = shutil.disk_usage(mount)
        return round(usage.free / usage.total * 100, 1)
    except OSError:
        return None


def _count_audio(root: Path) -> int:
    if not root.is_dir():
        return 0
    exts = {".mp3", ".m4a", ".wav", ".flac", ".aac"}
    return sum(
        1
        for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("._")
    )


def _latest_brief(ch_id: str) -> dict[str, Any] | None:
    paths = trend_drive_paths()
    if ch_id == "trend_drive_mv":
        manifest = paths["research"] / "latest_briefs_manifest.json"
        if manifest.is_file():
            man = json.loads(manifest.read_text(encoding="utf-8"))
            for fp in (man.get("files") or {}).get(ch_id) or []:
                p = Path(fp)
                if p.is_file():
                    return json.loads(p.read_text(encoding="utf-8"))
        return None
    ch_dir = paths["research"] / "channel_briefs" / ch_id
    if not ch_dir.is_dir():
        return None
    files = sorted(ch_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return None
    return json.loads(files[0].read_text(encoding="utf-8"))


def _write_production_hints(ch_id: str, brief: dict[str, Any] | None) -> Path | None:
    if not brief:
        return None
    paths = trend_drive_paths()
    out_dir = paths["research"] / "channel_ops" / ch_id
    out_dir.mkdir(parents=True, exist_ok=True)
    hints = {
        "channel_id": ch_id,
        "brief_id": brief.get("id"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "genre": brief.get("genre"),
        "title_templates": brief.get("title_templates") or [brief.get("title_style")],
        "tag_pool": brief.get("tag_pool") or brief.get("tags") or [],
        "suno_style": brief.get("suno_style"),
        "research_source": brief.get("research_source"),
        "primary_channel": brief.get("primary_channel"),
    }
    out = out_dir / "production_hints.json"
    out.write_text(json.dumps(hints, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def check_channel_readiness(ch_id: str) -> dict[str, Any]:
    routing = (_load_routing().get("channels") or {}).get(ch_id) or {}
    paths = trend_drive_paths()
    pipeline = SV_CACHE_PIPELINES.get(ch_id)
    audio_root: Path | None = None
    output_dir: Path | None = None

    if ch_id == "trend_drive_mv":
        cfg = load_config(TD_CONFIG)
        audio_root = Path(str(cfg.get("music_dir") or paths["suno"]))
        output_dir = Path(str(cfg.get("output_dir") or paths["renders"]))
    elif ch_id == "stateverge_music":
        cfg = load_config(EN_CONFIG)
        audio_root = Path(str(cfg["music_dir"]))
        output_dir = Path(str(cfg["output_dir"]))
    elif ch_id == "stateverge_music_zh":
        cfg = json.loads(ZH_CONFIG.read_text(encoding="utf-8"))
        audio_root = Path(str(cfg.get("audio_root") or ""))
        output_dir = Path(str(cfg.get("output_dir") or ""))
    elif ch_id == "stateverge_public_domain_classic":
        audio_root = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/07_public_domain")
        output_dir = Path("/Volumes/SV_CACHE/renders/stateverge_public_domain_classic_mvs")
    elif ch_id == "stateverge_sleep":
        for d in SLEEP_AUDIO_DIRS:
            if d.is_dir() and _count_audio(d) > 0:
                audio_root = d
                break
        output_dir = Path("/Volumes/SV_CACHE/sleep_deliverables")

    brief = _latest_brief(ch_id)
    render_count = 0
    if output_dir and output_dir.is_dir():
        render_count = sum(1 for p in output_dir.glob("*.mp4") if not p.name.startswith("._"))

    blocked: list[str] = []
    if ch_id != "trend_drive_mv" and pipeline and not pipeline.is_file():
        blocked.append(f"sv_cache_pipeline_missing:{pipeline}")
    if ch_id == "stateverge_music" and not pipeline and not EN_CONFIG.is_file():
        blocked.append("en_config_missing")
    free = _disk_free_pct(Path("/Volumes/SV_CACHE"))
    if free is not None and free < 5:
        blocked.append(f"sv_cache_disk_low:{free}%")

    return {
        "channel_id": ch_id,
        "label": routing.get("label") or ch_id,
        "content_class": routing.get("content_class"),
        "sv_backup_mounted": paths["root"].is_dir(),
        "sv_cache_mounted": Path("/Volumes/SV_CACHE").is_dir(),
        "sv_cache_free_pct": free,
        "safe_mode": SAFE_MODE_FLAG.is_file(),
        "pipeline_path": str(pipeline) if pipeline else None,
        "pipeline_exists": pipeline.is_file() if pipeline else None,
        "audio_root": str(audio_root) if audio_root else None,
        "audio_count": _count_audio(audio_root) if audio_root else 0,
        "output_dir": str(output_dir) if output_dir else None,
        "render_count": render_count,
        "brief_ready": brief is not None,
        "brief_id": (brief or {}).get("id"),
        "blocked": blocked,
        "ready": paths["root"].is_dir() and brief is not None and not blocked,
    }


def _run_pipeline_script(script: Path, *, limit: int) -> dict[str, Any]:
    cmd = [sys.executable, str(script), "--limit", str(limit)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, check=False)
        return {
            "status": "ok" if proc.returncode == 0 else "failed",
            "returncode": proc.returncode,
            "cmd": cmd,
            "stdout_tail": (proc.stdout or "")[-2000:],
            "stderr_tail": (proc.stderr or "")[-2000:],
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "cmd": cmd}
    except OSError as exc:
        return {"status": "error", "error": str(exc), "cmd": cmd}


def _dispatch_trend_drive(*, render_limit: int, skip_render: bool) -> dict[str, Any]:
    paths = trend_drive_paths()
    cfg = load_config(TD_CONFIG)
    out: dict[str, Any] = {"channel_id": "trend_drive_mv", "actions": []}

    brief = _latest_brief("trend_drive_mv")
    hints = _write_production_hints("trend_drive_mv", brief)
    if hints:
        out["actions"].append({"step": "production_hints", "path": str(hints)})

    prompts = write_suno_prompts_file()
    out["actions"].append({"step": "gen_prompts", "path": str(prompts), "count": len(json.loads(prompts.read_text()))})

    audio_ready = scan_music(cfg["music_dir"])
    out["audio_ready"] = len(audio_ready)
    if skip_render:
        out["status"] = "briefs_only"
        return out
    if not audio_ready:
        out["status"] = "blocked_no_audio"
        out["next"] = "python3 scripts/trend_drive/run_pipeline.py suno-generate"
        return out

    opts = RenderOpts(lyrics="none", use_ai_inspiration=False, review_queue=False)
    results = render_batch(cfg, render_limit, opts=opts, allow_repeat=False, limit=render_limit)
    rendered = [r for r in results if r.get("status") == "rendered"]
    out["render_results"] = results
    out["rendered_count"] = len(rendered)
    out["status"] = "rendered" if rendered else "render_failed"
    return out


def _dispatch_en_vocal(*, render_limit: int, skip_render: bool, force: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"channel_id": "stateverge_music", "actions": []}
    brief = _latest_brief("stateverge_music")
    hints = _write_production_hints("stateverge_music", brief)
    if hints:
        out["actions"].append({"step": "production_hints", "path": str(hints)})

    pipeline = SV_CACHE_PIPELINES["stateverge_music"]
    if pipeline.is_file():
        if skip_render:
            out["status"] = "pipeline_ready"
            return out
        out["pipeline"] = _run_pipeline_script(pipeline, limit=render_limit)
        out["status"] = out["pipeline"].get("status", "unknown")
        return out

    cfg = load_config(EN_CONFIG)
    for d in ("output_dir", "review_queue_dir", "cache_dir", "thumbnail_output_dir"):
        Path(str(cfg.get(d) or "")).mkdir(parents=True, exist_ok=True)

    audio_n = _count_audio(Path(str(cfg["music_dir"])))
    out["audio_count"] = audio_n
    out["fallback"] = "repo_native_music_channel"
    if skip_render:
        out["status"] = "briefs_only"
        return out
    if audio_n == 0:
        out["status"] = "blocked_no_audio"
        return out
    if SAFE_MODE_FLAG.is_file() and not force:
        out["status"] = "blocked_safe_mode"
        out["note"] = "Use --force to render despite SAFE_MODE"
        return out

    opts = RenderOpts(review_queue=True, use_ai_inspiration=True)
    results = render_batch(cfg, render_limit, opts=opts, allow_repeat=False, limit=render_limit)
    rendered = [r for r in results if r.get("status") == "rendered"]
    out["render_results"] = [{k: v for k, v in r.items() if k != "registry"} for r in results]
    out["rendered_count"] = len(rendered)
    out["status"] = "rendered" if rendered else "render_failed"
    return out


def _dispatch_zh(*, render_limit: int, skip_render: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"channel_id": "stateverge_music_zh", "actions": []}
    brief = _latest_brief("stateverge_music_zh")
    hints = _write_production_hints("stateverge_music_zh", brief)
    if hints:
        out["actions"].append({"step": "production_hints", "path": str(hints)})

    pipeline = SV_CACHE_PIPELINES["stateverge_music_zh"]
    cfg = json.loads(ZH_CONFIG.read_text(encoding="utf-8"))
    out["audio_count"] = _count_audio(Path(str(cfg.get("audio_root") or "")))

    if pipeline.is_file() and not skip_render:
        out["pipeline"] = _run_pipeline_script(pipeline, limit=render_limit)
        out["status"] = out["pipeline"].get("status", "unknown")
        return out

    out["status"] = "blocked_pipeline_missing"
    out["bootstrap"] = "python3 scripts/music_zh/bootstrap_stateverge_music_zh_channel.py"
    out["note"] = "ZH MV requires SV_CACHE pipeline — bootstrap from restored EN auto tree"
    return out


def _dispatch_pd(*, render_limit: int, skip_render: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"channel_id": "stateverge_public_domain_classic", "actions": []}
    brief = _latest_brief("stateverge_public_domain_classic")
    hints = _write_production_hints("stateverge_public_domain_classic", brief)
    if hints:
        out["actions"].append({"step": "production_hints", "path": str(hints)})

    pipeline = SV_CACHE_PIPELINES["stateverge_public_domain_classic"]
    audio_n = _count_audio(Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/07_public_domain"))
    out["audio_count"] = audio_n
    out["note"] = "PD Classic: research drives title/SEO; Suno uses composition library"

    if pipeline.is_file() and not skip_render:
        out["pipeline"] = _run_pipeline_script(pipeline, limit=render_limit)
        out["status"] = out["pipeline"].get("status", "unknown")
        return out

    out["status"] = "seo_hints_only"
    out["bootstrap"] = "python3 scripts/music_pd/mv_pipeline_bootstrap.py"
    return out


def _dispatch_sleep(*, skip_render: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"channel_id": "stateverge_sleep", "actions": []}
    brief = _latest_brief("stateverge_sleep")
    hints = _write_production_hints("stateverge_sleep", brief)
    if hints:
        out["actions"].append({"step": "production_hints", "path": str(hints)})

    audio_dir = next((d for d in SLEEP_AUDIO_DIRS if d.is_dir() and _count_audio(d) > 0), None)
    out["audio_dir"] = str(audio_dir) if audio_dir else None
    if skip_render or not audio_dir:
        out["status"] = "briefs_only" if skip_render else "blocked_no_audio"
        return out

    script = CODE_ROOT / "scripts" / "suno" / "build_sleep_video_v1.py"
    out_dir = Path("/Volumes/SV_CACHE/sleep_deliverables")
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(script),
        "--audio-dir",
        str(audio_dir),
        "--output-dir",
        str(out_dir),
        "--target-hours",
        "2",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, check=False)
        out["sleep_build"] = {
            "returncode": proc.returncode,
            "stdout_tail": (proc.stdout or "")[-1500:],
            "stderr_tail": (proc.stderr or "")[-1500:],
        }
        out["status"] = "rendered" if proc.returncode == 0 else "render_failed"
    except (subprocess.TimeoutExpired, OSError) as exc:
        out["status"] = "render_failed"
        out["error"] = str(exc)
    return out


DISPATCHERS = {
    "trend_drive_mv": _dispatch_trend_drive,
    "stateverge_music": _dispatch_en_vocal,
    "stateverge_music_zh": _dispatch_zh,
    "stateverge_public_domain_classic": _dispatch_pd,
    "stateverge_sleep": _dispatch_sleep,
}


def dispatch_channel(
    ch_id: str,
    *,
    render_limit: int = 1,
    skip_render: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    fn = DISPATCHERS.get(ch_id)
    if not fn:
        return {"channel_id": ch_id, "status": "unknown_channel"}
    if ch_id in ("stateverge_music",):
        return fn(render_limit=render_limit, skip_render=skip_render, force=force)
    if ch_id == "stateverge_sleep":
        return fn(skip_render=skip_render)
    return fn(render_limit=render_limit, skip_render=skip_render)


def run_orchestrate_cycle(
    *,
    token_path: Path | None = None,
    channels: list[str] | None = None,
    refresh_research: bool = True,
    apply_briefs: bool = True,
    dispatch: bool = True,
    render_limit_per_channel: int = 1,
    skip_render: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Full cycle: research → apply briefs → dispatch all channels."""
    t0 = datetime.now(timezone.utc)
    paths = trend_drive_paths()
    ch_ids = channels or list_music_channels()
    report: dict[str, Any] = {
        "orchestrator": "music_research_orchestrator_v1",
        "started_at": t0.isoformat(),
        "channels": ch_ids,
        "phases": {},
    }

    if not paths["root"].is_dir():
        report["status"] = "blocked_sv_backup_unmounted"
        return report

    readiness = {ch: check_channel_readiness(ch) for ch in ch_ids}
    report["phases"]["readiness"] = readiness

    if refresh_research:
        research = run_research(token_path=token_path)
        report["phases"]["research"] = {
            "report_id": research.get("report_id"),
            "executive_summary": research.get("executive_summary"),
            "channel_recommendations": {
                k: {"status": v.get("status"), "top_niche": v.get("top_niche")}
                for k, v in (research.get("channel_recommendations") or {}).items()
            },
        }
    else:
        latest = paths["research"] / "latest_research.json"
        if not latest.is_file():
            report["status"] = "blocked_no_research"
            return report
        research = json.loads(latest.read_text(encoding="utf-8"))
        report["phases"]["research"] = {"report_id": research.get("report_id"), "reused": True}

    if apply_briefs:
        manifest = apply_research_to_briefs(research, write_repo=True, write_hdd=True)
        report["phases"]["briefs"] = manifest

    if dispatch:
        dispatch_results: dict[str, Any] = {}
        for ch_id in ch_ids:
            dispatch_results[ch_id] = dispatch_channel(
                ch_id,
                render_limit=render_limit_per_channel,
                skip_render=skip_render,
                force=force,
            )
        report["phases"]["dispatch"] = dispatch_results

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["elapsed_sec"] = round((datetime.now(timezone.utc) - t0).total_seconds(), 1)
    report["status"] = "complete"

    out_path = paths["research"] / "latest_orchestrator_run.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    report["report_path"] = str(out_path)
    return report
