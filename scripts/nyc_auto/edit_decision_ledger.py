#!/usr/bin/env python3
"""Edit Decision Ledger — append-only JSONL of pick/cut/upload decisions.

Never uploads. Fail-open: I/O errors are swallowed so publish pipelines stay up.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
_DEFAULT_CFG = _REPO / "config" / "edit_learning_agent_v1.json"
_VIDEO_ID_RE = re.compile(r"(?:OK video_id=|watch\?v=|/shorts/)([A-Za-z0-9_-]{6,})")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_agent_cfg(repo: Path | None = None) -> dict[str, Any]:
    root = repo or _REPO
    path = root / "config" / "edit_learning_agent_v1.json"
    if not path.is_file():
        path = _DEFAULT_CFG
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def decisions_path(repo: Path | None = None, cfg: dict[str, Any] | None = None) -> Path:
    root = repo or _REPO
    cfg = cfg if cfg is not None else load_agent_cfg(root)
    rel = ((cfg.get("paths") or {}).get("decisions") or "data/edit_agent/decisions.jsonl")
    p = Path(rel)
    return p if p.is_absolute() else root / p


def source_id_for(path: str | Path) -> str:
    s = str(path)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def parse_video_id_from_text(text: str) -> str:
    if not text:
        return ""
    m = _VIDEO_ID_RE.search(text)
    return m.group(1) if m else ""


def append_decision(
    record: dict[str, Any],
    *,
    repo: Path | None = None,
    cfg: dict[str, Any] | None = None,
) -> str | None:
    """Append one decision row. Returns decision_id or None on failure."""
    try:
        root = repo or _REPO
        cfg = cfg if cfg is not None else load_agent_cfg(root)
        path = decisions_path(root, cfg)
        path.parent.mkdir(parents=True, exist_ok=True)
        row = dict(record)
        did = str(row.get("decision_id") or "").strip() or uuid.uuid4().hex[:12]
        row["decision_id"] = did
        row.setdefault("ts", _utc())
        row.setdefault("agent", "edit_learning_agent_v1")
        src = row.get("source_path") or ""
        if src and not row.get("source_id"):
            row["source_id"] = source_id_for(src)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return did
    except Exception:
        return None


def update_video_id(
    decision_id: str,
    video_id: str,
    *,
    repo: Path | None = None,
    extra: dict[str, Any] | None = None,
) -> bool:
    """Rewrite matching decision with video_id (small-file rewrite). Fail-open."""
    if not decision_id or not video_id:
        return False
    try:
        root = repo or _REPO
        path = decisions_path(root)
        if not path.is_file():
            return False
        lines = path.read_text(encoding="utf-8").splitlines()
        out: list[str] = []
        found = False
        for line in lines:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                out.append(line)
                continue
            if str(row.get("decision_id") or "") == decision_id:
                row["video_id"] = video_id
                row["video_id_set_at"] = _utc()
                if extra:
                    row.update(extra)
                found = True
            out.append(json.dumps(row, ensure_ascii=False))
        if found:
            path.write_text("\n".join(out) + "\n", encoding="utf-8")
        else:
            append_decision(
                {
                    "decision_id": decision_id,
                    "video_id": video_id,
                    "sku": "unknown",
                    "channel": "unknown",
                    **(extra or {}),
                },
                repo=root,
            )
        return True
    except Exception:
        return False


def iter_decisions(repo: Path | None = None) -> list[dict[str, Any]]:
    path = decisions_path(repo)
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    except OSError:
        return []
    return rows


def index_by_video_id(repo: Path | None = None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in iter_decisions(repo):
        vid = str(row.get("video_id") or "").strip()
        if vid:
            out[vid] = row
    return out


def record_pick_cut(
    *,
    channel: str,
    sku: str,
    source_path: str | Path,
    cut_start: float = 0.0,
    cut_end: float | None = None,
    duration: float | None = None,
    pick_score: float | None = None,
    feature_snapshot: dict[str, Any] | None = None,
    clean_cuts: list[Any] | None = None,
    title_template_id: str = "",
    video_id: str = "",
    extra: dict[str, Any] | None = None,
    repo: Path | None = None,
) -> str | None:
    """Convenience writer used by long/shorts/ferry pipelines."""
    src = str(source_path)
    end = float(cut_end) if cut_end is not None else (
        float(cut_start) + float(duration) if duration is not None else float(cut_start)
    )
    dur = float(duration) if duration is not None else max(0.0, end - float(cut_start))
    row: dict[str, Any] = {
        "channel": channel,
        "sku": sku,
        "source_path": src,
        "source_id": source_id_for(src),
        "cut_start": round(float(cut_start), 3),
        "cut_end": round(end, 3),
        "duration": round(dur, 3),
        "clean_cuts": clean_cuts or [],
        "title_template_id": title_template_id or "",
        "video_id": video_id or "",
    }
    if pick_score is not None:
        row["pick_score"] = float(pick_score)
    if feature_snapshot:
        row["feature_snapshot"] = feature_snapshot
    if extra:
        row.update(extra)
    return append_decision(row, repo=repo)
