#!/usr/bin/env python3
"""Full-autonomy permission helpers for StateVerge publish/edit agents."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
_PERMS = _REPO / "config" / "agent_permissions.json"


def load_permissions(repo: Path | None = None) -> dict[str, Any]:
    root = repo or _REPO
    path = root / "config" / "agent_permissions.json"
    if not path.is_file():
        path = _PERMS
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def is_full_autonomy(repo: Path | None = None) -> bool:
    data = load_permissions(repo)
    if str(data.get("autonomy_mode") or "").lower() == "full":
        return True
    perms = data.get("permissions") or {}
    return bool(perms.get("auto_publish_without_review") and perms.get("real_upload"))


def upload_policy(repo: Path | None = None) -> dict[str, Any]:
    return (load_permissions(repo).get("upload_policy") or {})


def agent_may_privacy(privacy: str, *, repo: Path | None = None) -> bool:
    pol = upload_policy(repo)
    allowed = {str(x).lower() for x in (pol.get("allowed_privacy") or ["private"])}
    return privacy.strip().lower() in allowed


def should_force_private_for_agent(*, privacy: str, publish_at: str = "", repo: Path | None = None) -> bool:
    """Under full autonomy, do not force private unless policy forbids the target privacy."""
    if not is_full_autonomy(repo):
        return True
    if (publish_at or "").strip():
        # Scheduled public: YouTube API needs private + publishAt
        return False
    p = (privacy or "private").strip().lower()
    if p == "private":
        return False
    return not agent_may_privacy(p, repo=repo)


def write_review_queue_default(repo: Path | None = None) -> bool:
    if is_full_autonomy(repo):
        return bool(upload_policy(repo).get("write_review_queue", False))
    return True
