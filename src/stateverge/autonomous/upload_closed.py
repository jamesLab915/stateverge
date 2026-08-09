"""Idempotent PRIVATE YouTube upload for closed-loop verification."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.youtube_auth import YoutubeAuthError, auth_health, classify_oauth_error


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def idempotency_key(*, asset_id: str, render_path: str, metadata_version: str) -> str:
    raw = f"{asset_id}|{render_path}|{metadata_version}|private"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def render_id_for(path: str) -> str:
    return hashlib.sha1(path.encode("utf-8")).hexdigest()[:16]


def pick_upload_candidate(db: AutonomousDB) -> dict[str, Any] | None:
    """Prefer METADATA_READY with derived preview and no youtube_video_id."""
    rows = db.list_by_status("METADATA_READY", limit=50)
    previews = []
    others = []
    for r in rows:
        if r.get("youtube_video_id"):
            continue
        rp = str(r.get("render_path") or "")
        if not rp or not Path(rp).is_file():
            continue
        if "autonomous/renders" in rp and rp.endswith("_preview.mp4"):
            previews.append(r)
        else:
            others.append(r)
    return (previews or others or [None])[0]


def upload_private_once(db: AutonomousDB, cfg: dict[str, Any]) -> dict[str, Any]:
    limits = cfg.get("limits") or {}
    max_day = int(limits.get("max_uploads_per_day") or 3)
    if db.uploads_today() >= max_day:
        return {"uploaded": 0, "skipped": "daily_upload_limit"}

    health = auth_health()
    if not health.get("ok"):
        return {
            "uploaded": 0,
            "skipped": "oauth",
            "publisher": health.get("publisher"),
            "attention": health.get("attention") or "NEEDS_ACCOUNT_REAUTH",
            "error": health.get("error") or health.get("message"),
        }

    row = pick_upload_candidate(db)
    if not row:
        return {"uploaded": 0, "skipped": "no_metadata_ready_candidate"}

    aid = row["asset_id"]
    # re-fetch authoritative row (avoid stale candidate)
    row = db.get(aid) or row
    if row.get("youtube_video_id"):
        return {"uploaded": 0, "skipped": "already_has_youtube_id", "asset_id": aid}

    meta: dict[str, Any] = {}
    try:
        meta = json.loads(row.get("meta_json") or "{}")
    except Exception:
        meta = {}
    yt_meta = meta.get("youtube_metadata") or {}
    metadata_version = hashlib.sha1(
        json.dumps(yt_meta, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:12]
    render_path = str(row.get("render_path"))
    rid = render_id_for(render_path)
    key = idempotency_key(asset_id=aid, render_path=render_path, metadata_version=metadata_version)

    existing = db.get_upload_by_key(key)
    if existing and existing.get("youtube_video_id") and existing.get("status") == "success":
        db.transition(
            aid,
            "UPLOADED",
            fields={"youtube_video_id": existing["youtube_video_id"]},
        )
        try:
            db.transition(aid, "ANALYTICS_PENDING")
        except Exception:
            pass
        return {
            "uploaded": 0,
            "skipped": "idempotent_replay",
            "youtube_video_id": existing["youtube_video_id"],
            "asset_id": aid,
        }

    upload_id = f"up_{uuid.uuid4().hex[:12]}"
    privacy = str((cfg.get("upload") or {}).get("privacy") or "private")
    if privacy != "private":
        # closed-loop verification must be private
        privacy = "private"

    db.record_upload(
        {
            "upload_id": upload_id,
            "idempotency_key": key,
            "asset_id": aid,
            "render_path": render_path,
            "render_id": rid,
            "strategy_version": row.get("strategy_version"),
            "experiment_id": row.get("experiment_id"),
            "metadata_version": metadata_version,
            "privacy_status": privacy,
            "status": "pending",
            "created_at": _utc(),
        }
    )
    db.transition(aid, "UPLOAD_PENDING")

    root = repo_root()
    py = root / ".venv" / "bin" / "python3"
    uploader = root / "scripts" / "nyc_auto" / "youtube_upload_direct_nyc.py"
    title = str(yt_meta.get("title") or f"NYC Autonomous Test {aid}")[:100]
    # mark test clearly in title for private closed-loop
    if "[AUTOTEST]" not in title:
        title = f"[AUTOTEST] {title}"[:100]
    desc = str(yt_meta.get("description") or "")
    desc = (
        f"{desc}\n\n---\nStateVerge autonomous closed-loop test.\n"
        f"asset_id={aid}\nrender_id={rid}\nstrategy={row.get('strategy_version')}\n"
        f"experiment={row.get('experiment_id')}\nmetadata_version={metadata_version}\n"
    )
    cmd = [
        str(py if py.is_file() else sys.executable),
        str(uploader),
        "--video",
        render_path,
        "--title",
        title,
        "--description",
        desc,
        "--privacy",
        "private",
        "--tags",
        "NYC,driving,StateVerge,autotest",
    ]
    try:
        r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=1800)
    except Exception as exc:
        info = classify_oauth_error(exc)
        db.record_upload(
            {
                "upload_id": upload_id,
                "idempotency_key": key,
                "asset_id": aid,
                "render_path": render_path,
                "render_id": rid,
                "strategy_version": row.get("strategy_version"),
                "experiment_id": row.get("experiment_id"),
                "metadata_version": metadata_version,
                "privacy_status": privacy,
                "status": "error",
                "error": info["message"],
                "raw": info,
            }
        )
        db.transition(aid, "NEEDS_ATTENTION", error=info.get("attention") or "upload_error")
        return {"uploaded": 0, "error": info, "asset_id": aid}

    text = (r.stdout or "") + "\n" + (r.stderr or "")
    vid = ""
    try:
        # Multi-line JSON block from youtube_upload_direct_nyc
        stdout = r.stdout or ""
        if '"video_id"' in stdout:
            start = stdout.find("{")
            while start != -1:
                depth = 0
                for i, ch in enumerate(stdout[start:], start=start):
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            chunk = stdout[start : i + 1]
                            try:
                                payload = json.loads(chunk)
                                if payload.get("video_id"):
                                    vid = str(payload["video_id"])
                                    break
                            except json.JSONDecodeError:
                                break
                if vid:
                    break
                start = stdout.find("{", start + 1)
        if not vid:
            sys.path.insert(0, str(root / "scripts" / "nyc_auto"))
            from edit_decision_ledger import parse_video_id_from_text

            vid = parse_video_id_from_text(text) or ""
    except Exception:
        vid = ""

    if r.returncode != 0 or not vid:
        # duplicate skip may still have id in ledger — treat carefully
        err = f"upload_failed_rc={r.returncode}"
        if "invalid_grant" in text.lower():
            err = "NEEDS_ACCOUNT_REAUTH"
        db.record_upload(
            {
                "upload_id": upload_id,
                "idempotency_key": key,
                "asset_id": aid,
                "render_path": render_path,
                "render_id": rid,
                "strategy_version": row.get("strategy_version"),
                "experiment_id": row.get("experiment_id"),
                "metadata_version": metadata_version,
                "privacy_status": privacy,
                "status": "error",
                "error": err,
                "raw": {"stdout": (r.stdout or "")[-2000:], "stderr": (r.stderr or "")[-2000:]},
            }
        )
        attention = "NEEDS_ACCOUNT_REAUTH" if "NEEDS_ACCOUNT_REAUTH" in err else err
        db.transition(aid, "NEEDS_ATTENTION", error=attention)
        return {"uploaded": 0, "error": err, "asset_id": aid, "stdout_tail": (r.stdout or "")[-500:]}

    upload_row = {
        "upload_id": upload_id,
        "idempotency_key": key,
        "asset_id": aid,
        "render_path": render_path,
        "render_id": rid,
        "youtube_video_id": vid,
        "strategy_version": row.get("strategy_version"),
        "experiment_id": row.get("experiment_id"),
        "metadata_version": metadata_version,
        "privacy_status": "private",
        "status": "success",
        "raw": {"uploaded_at": _utc(), "title": title},
        "created_at": _utc(),
    }
    db.record_upload(upload_row)
    meta["youtube_upload"] = upload_row
    db.transition(
        aid,
        "UPLOADED",
        fields={
            "youtube_video_id": vid,
            "meta_json": json.dumps(meta),
        },
    )
    db.transition(aid, "ANALYTICS_PENDING")
    return {
        "uploaded": 1,
        "asset_id": aid,
        "youtube_video_id": vid,
        "upload": upload_row,
    }
