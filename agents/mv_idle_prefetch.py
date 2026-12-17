"""Idle-time MV prefetch — render review-ready packages ahead of publish schedule."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from agents.idle_gate import idle_ok
from agents.music_titles import pick_song_title, slugify
from agents.music_video_renderer import scan_music
from agents.registry import is_music_published
from agents.review_audit import is_package_complete
from agents.youtube_packager import review_queue_root

_LOG = logging.getLogger("agents.mv_idle_prefetch")


def prefetch_target_count(cfg: dict[str, Any], *, days: int | None = None) -> int:
    d = days if days is not None else int(cfg.get("mv_idle_prefetch_days") or cfg.get("lyrics_asr_prefetch_days") or 2)
    per_day = int(
        cfg.get("mv_idle_songs_per_day")
        or cfg.get("lyrics_asr_songs_per_day")
        or cfg.get("schedule_daily_limit")
        or 3
    )
    return max(1, d * per_day)


def _package_uploaded(package_dir: Path) -> bool:
    meta_path = package_dir / "youtube_metadata.json"
    if not meta_path.is_file():
        return False
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if data.get("video_id") or data.get("youtube_url"):
        return True
    sheet = package_dir.parent / "review_sheet.csv"
    if sheet.is_file():
        slug = package_dir.name
        for line in sheet.read_text(encoding="utf-8").splitlines()[1:]:
            parts = line.split(",")
            if parts and parts[0] == slug and len(parts) > 12 and parts[12].strip():
                return True
    return False


def count_review_buffer(cfg: dict[str, Any]) -> dict[str, int]:
    """Count complete review packages waiting to publish."""
    root = review_queue_root(cfg)
    stats = {"complete_ready": 0, "complete_uploaded": 0, "incomplete": 0}
    if not root.is_dir():
        return stats
    for d in sorted(root.iterdir()):
        if not d.is_dir() or d.name.startswith("_"):
            continue
        if not is_package_complete(d):
            stats["incomplete"] += 1
            continue
        if _package_uploaded(d):
            stats["complete_uploaded"] += 1
        else:
            stats["complete_ready"] += 1
    return stats


def music_without_package(cfg: dict[str, Any]) -> list[Path]:
    """Tracks with no complete review package yet."""
    root = review_queue_root(cfg)
    out: list[Path] = []
    for m in scan_music(cfg["music_dir"]):
        if is_music_published(m, cfg):
            continue
        slug = slugify(pick_song_title(m))
        pkg = root / slug
        if not is_package_complete(pkg):
            out.append(m)
    return out


def mv_idle_prefetch_cmd(
    cfg: dict[str, Any],
    *,
    force: bool = False,
    dry_run: bool = False,
    days: int | None = None,
    limit: int | None = None,
    all_pending: bool = False,
    prefetch_asr: bool = True,
    render_fn: Any = None,
    asr_fn: Any = None,
) -> dict[str, Any]:
    """
    When machine is idle, render MVs into review queue until buffer is full.
    Default buffer: mv_idle_prefetch_days × schedule_daily_limit (usually 6).
    """
    warnings: list[str] = []
    if not force and not dry_run and not idle_ok(warnings=warnings):
        return {
            "status": "skipped",
            "reason": "machine_not_idle",
            "warnings": warnings,
        }

    buffer = count_review_buffer(cfg)
    target = prefetch_target_count(cfg, days=days)
    ready = buffer["complete_ready"]
    if all_pending:
        need = len(music_without_package(cfg))
    else:
        need = max(0, target - ready)

    if limit is not None:
        need = min(need, limit)

    report: dict[str, Any] = {
        "status": "ok",
        "idle_forced": force,
        "dry_run": dry_run,
        "buffer_target": target,
        "buffer_ready": ready,
        "buffer_stats": buffer,
        "mv_to_render": need,
        "warnings": warnings,
    }

    if need <= 0:
        report["reason"] = "buffer_full"
        return report

    pending_music = music_without_package(cfg)[:need]
    report["pending_music"] = [str(p) for p in pending_music]

    if dry_run:
        report["reason"] = "dry_run"
        return report

    # Optional: warm ASR cache first so render is faster
    if prefetch_asr and cfg.get("lyrics_asr_enabled", True):
        asr = asr_fn
        if asr is None:
            from agents.lyrics_asr import prefetch_lyrics_asr

            asr = prefetch_lyrics_asr
        try:
            report["asr_prefetch"] = asr(
                cfg,
                pending_music,
                refresh=False,
                target_uncached=len(pending_music),
            )
        except Exception as exc:
            report["asr_prefetch_error"] = str(exc)
            _LOG.warning("ASR prefetch failed: %s", exc)

    render = render_fn
    if render is None:
        from agents.music_channel import RenderOpts, render_batch

        def _render(c: dict, n: int) -> list[dict]:
            opts = RenderOpts(review_queue=True, resume=True)
            return render_batch(c, n, limit=n, resume=True, opts=opts)

        render = _render

    _LOG.info("mv-idle-prefetch: rendering %d MV(s)", need)
    print(f"[mv-idle-prefetch] rendering {need} MV(s)...", flush=True)
    results = render(cfg, need)
    rendered = sum(1 for r in results if r.get("status") == "rendered")
    failed = sum(1 for r in results if r.get("status") == "failed")

    report["render_results"] = results
    report["rendered"] = rendered
    report["failed"] = failed
    report["buffer_after"] = count_review_buffer(cfg)
    return report
