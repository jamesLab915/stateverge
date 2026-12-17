"""Auto QC V2 — EDIT_QC_SCORE + upload-ready gate."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stateverge.autonomous.qc import qc_media
from stateverge.editor.config import load_editor_config


def edit_qc(
    *,
    edl: dict[str, Any],
    preview_path: Path | None = None,
    color_report: dict[str, Any] | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = cfg or load_editor_config()
    th = float((cfg.get("thresholds") or {}).get("edit_qc_min", 70))
    score = 100.0
    failures: list[str] = []
    checks: dict[str, Any] = {}

    stats = edl.get("stats") or {}
    keep = float(stats.get("keep_shorten_protected_sec") or 0)
    checks["predicted_duration_sec"] = keep
    if keep < 20:
        score -= 40
        failures.append("predicted_duration_too_short")
    if not edl.get("timeline"):
        score -= 25
        failures.append("empty_timeline")
    if not (edl.get("segments") or {}).get("KEEP") and not (edl.get("segments") or {}).get("PROTECTED"):
        score -= 30
        failures.append("no_keep_segments")

    # discontinuity: REMOVE holes that break protected neighbors already handled in engine
    remove_ratio = 0.0
    total = keep + float(stats.get("remove_sec") or 0)
    if total > 0:
        remove_ratio = float(stats.get("remove_sec") or 0) / total
    checks["remove_ratio"] = round(remove_ratio, 3)
    if remove_ratio > 0.95:
        score -= 20
        failures.append("almost_everything_removed")

    if color_report and not color_report.get("ok", True):
        score -= 10
        failures.append("color_qc_flags")

    media_qc = None
    if preview_path and preview_path.is_file():
        media_qc = qc_media(preview_path)
        checks["media_qc"] = media_qc.get("checks")
        if not media_qc.get("ok"):
            score -= 25
            failures.extend([f"media:{x}" for x in (media_qc.get("failures") or [])])
    else:
        checks["media_qc"] = "PREVIEW_NOT_RENDERED"
        # plan-only QC still valid
        score -= 5

    # placeholder detectors not yet wired
    checks["black_frames"] = "NOT_AVAILABLE"
    checks["frozen_frames"] = "NOT_AVAILABLE"
    checks["corrupted_frames"] = "NOT_AVAILABLE"
    checks["audio_clipping"] = "NOT_AVAILABLE"
    checks["duplicate_segment"] = "HEURISTIC_ONLY"

    score = max(0.0, min(100.0, score))
    upload_ready = score >= th and "predicted_duration_too_short" not in failures
    status = "PASS" if upload_ready else ("REVIEW_REQUIRED" if score >= th - 15 else "FAIL")

    return {
        "EDIT_QC_SCORE": round(score, 2),
        "threshold": th,
        "upload_ready": upload_ready,
        "status": status,
        "failures": failures,
        "checks": checks,
        "repair_attempted": False,
        "media_qc": media_qc,
    }


def try_repair_once(edl: dict[str, Any], qc: dict[str, Any]) -> dict[str, Any]:
    """Single automatic repair: if too aggressive remove, promote SHORTEN neighbors."""
    if qc.get("upload_ready"):
        return {"repaired": False, "edl": edl, "qc": qc}
    # Soften: convert some REMOVE to SHORTEN for first/last 10%
    segs = edl.get("segments") or {}
    removed = list(segs.get("REMOVE") or [])
    if not removed:
        return {"repaired": False, "edl": edl, "qc": qc}
    promote = removed[: max(1, len(removed) // 10)]
    segs = dict(segs)
    segs["REMOVE"] = removed[len(promote) :]
    segs["SHORTEN"] = list(segs.get("SHORTEN") or []) + [
        {**r, "reasons": list(r.get("reasons") or []) + ["qc_repair_promote"]} for r in promote
    ]
    new_edl = dict(edl)
    new_edl["segments"] = segs
    # recompute keep duration roughly
    keep = float((edl.get("stats") or {}).get("keep_shorten_protected_sec") or 0)
    add = sum(float(r.get("duration") or 0) * 0.3 for r in promote)
    stats = dict(edl.get("stats") or {})
    stats["keep_shorten_protected_sec"] = round(keep + add, 2)
    stats["remove_sec"] = round(max(0.0, float(stats.get("remove_sec") or 0) - add), 2)
    new_edl["stats"] = stats
    new_qc = edit_qc(edl=new_edl, preview_path=None)
    new_qc["repair_attempted"] = True
    if not new_qc.get("upload_ready"):
        new_qc["status"] = "REVIEW_REQUIRED"
    return {"repaired": True, "edl": new_edl, "qc": new_qc}
