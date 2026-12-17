"""Structured logging, per-job records, resume state, and progress/ETA.

Three concerns live here:
    * `setup_logging` / module logger -> human-readable pipeline.log + console.
    * `JobLog` -> one JSON record per video (source, frame count, per-stage
      durations, errors) written under logs/.
    * `StateStore` -> logs/state.json tracking per-video status + completed
      stages, enabling crash recovery / resume.
    * `track()` -> tqdm progress bar with ETA (graceful fallback w/o tqdm).
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterable

try:
    from tqdm import tqdm
except Exception:  # pragma: no cover
    tqdm = None

_LOG = logging.getLogger("stateverge_anime")

STAGES = ["extract", "stylize", "rife", "assemble"]


def setup_logging(logs_dir: str, level: int = logging.INFO) -> logging.Logger:
    """Configure the root pipeline logger (console + rotating-ish file)."""
    os.makedirs(logs_dir, exist_ok=True)
    if _LOG.handlers:
        return _LOG
    _LOG.setLevel(level)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    _LOG.addHandler(ch)

    fh = logging.FileHandler(os.path.join(logs_dir, "pipeline.log"), encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    _LOG.addHandler(fh)
    return _LOG


def get_logger() -> logging.Logger:
    return _LOG


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Per-job log record
# ---------------------------------------------------------------------------
class JobLog:
    """Accumulates one JSON record for a single video and flushes to disk."""

    def __init__(self, logs_dir: str, job: str, source_video: str):
        self.path = os.path.join(logs_dir, f"{job}.json")
        self.data: dict = {
            "job": job,
            "source_video": source_video,
            "started_at": _now_iso(),
            "finished_at": None,
            "status": "running",
            "frame_count": 0,
            "stages": {},        # stage -> {seconds, ...}
            "errors": [],
        }
        self._flush()

    def set(self, key: str, value) -> None:
        self.data[key] = value
        self._flush()

    def error(self, message: str) -> None:
        self.data["errors"].append({"at": _now_iso(), "message": message})
        self._flush()

    @contextmanager
    def stage(self, name: str):
        """Time a stage; record duration and re-raise + log on failure."""
        start = time.time()
        _LOG.info("[%s] %s: start", self.data["job"], name)
        try:
            yield
        except Exception as exc:  # noqa: BLE001
            dur = round(time.time() - start, 2)
            self.data["stages"][name] = {"seconds": dur, "ok": False}
            self.error(f"{name}: {exc}")
            _LOG.error("[%s] %s: FAILED after %.1fs: %s",
                       self.data["job"], name, dur, exc)
            raise
        else:
            dur = round(time.time() - start, 2)
            self.data["stages"][name] = {"seconds": dur, "ok": True}
            _LOG.info("[%s] %s: done in %.1fs", self.data["job"], name, dur)
            self._flush()

    def finish(self, status: str) -> None:
        self.data["status"] = status
        self.data["finished_at"] = _now_iso()
        total = sum(s.get("seconds", 0) for s in self.data["stages"].values())
        self.data["total_seconds"] = round(total, 2)
        self._flush()

    def _flush(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2)
        os.replace(tmp, self.path)


# ---------------------------------------------------------------------------
# Resume / crash-recovery state
# ---------------------------------------------------------------------------
class StateStore:
    """Thread-safe JSON store of per-video status + completed stages."""

    def __init__(self, logs_dir: str):
        self.path = os.path.join(logs_dir, "state.json")
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        if os.path.isfile(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def _save(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self._data, fh, indent=2)
        os.replace(tmp, self.path)

    def get(self, job: str) -> dict:
        with self._lock:
            return dict(self._data.get(job, {}))

    def status(self, job: str) -> str:
        return self.get(job).get("status", "new")

    def set_status(self, job: str, status: str, **extra) -> None:
        with self._lock:
            rec = self._data.setdefault(job, {"stages_done": []})
            rec["status"] = status
            rec["updated_at"] = _now_iso()
            rec.update(extra)
            self._save()

    def mark_stage(self, job: str, stage: str) -> None:
        with self._lock:
            rec = self._data.setdefault(job, {"stages_done": []})
            done = rec.setdefault("stages_done", [])
            if stage not in done:
                done.append(stage)
            rec["updated_at"] = _now_iso()
            self._save()

    def stage_done(self, job: str, stage: str) -> bool:
        return stage in self.get(job).get("stages_done", [])

    def reset(self, job: str) -> None:
        with self._lock:
            self._data.pop(job, None)
            self._save()

    def unfinished(self) -> list[str]:
        """Jobs left in a running/failed state (candidates for resume)."""
        with self._lock:
            return [j for j, r in self._data.items()
                    if r.get("status") in ("running", "failed")]


# ---------------------------------------------------------------------------
# Progress + ETA
# ---------------------------------------------------------------------------
def track(iterable: Iterable, desc: str, total: int | None = None):
    """Yield items with a tqdm progress bar + ETA, or a plain fallback."""
    if tqdm is not None:
        yield from tqdm(iterable, desc=desc, total=total, unit="frame",
                        dynamic_ncols=True)
        return

    # Fallback: periodic textual progress with a rough ETA.
    start = time.time()
    count = 0
    for item in iterable:
        yield item
        count += 1
        if total and (count % 10 == 0 or count == total):
            elapsed = time.time() - start
            rate = count / elapsed if elapsed else 0
            eta = (total - count) / rate if rate else 0
            _LOG.info("%s: %d/%d (%.1f%%) ETA %.0fs",
                      desc, count, total, 100 * count / total, eta)
