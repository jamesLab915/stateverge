"""Shared config, logging, paths, and safe subprocess helpers."""

from __future__ import annotations

import json
import logging
import subprocess
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

_PROJECT_ROOT: Path | None = None
_CONFIG: dict[str, Any] | None = None
_LOGGER: logging.Logger | None = None


def project_root() -> Path:
    global _PROJECT_ROOT
    if _PROJECT_ROOT is None:
        _PROJECT_ROOT = Path(__file__).resolve().parent.parent
    return _PROJECT_ROOT


def get_config() -> dict[str, Any]:
    global _CONFIG
    if _CONFIG is None:
        cfg_path = project_root() / "config.yaml"
        with cfg_path.open(encoding="utf-8") as fh:
            _CONFIG = yaml.safe_load(fh) or {}
    return _CONFIG


def resolve_path(key: str) -> Path:
    """Resolve a path from config.paths relative to project root."""
    cfg = get_config()
    rel = (cfg.get("paths") or {}).get(key) or key
    p = Path(rel)
    return p if p.is_absolute() else project_root() / p


def db_path() -> Path:
    cfg = get_config()
    db_dir = resolve_path("db_dir")
    name = (cfg.get("database") or {}).get("filename") or "media_index.db"
    return db_dir / name


def ensure_dirs() -> None:
    cfg = get_config()
    for key in (cfg.get("paths") or {}):
        resolve_path(key).mkdir(parents=True, exist_ok=True)
    resolve_path("output_long_dir").mkdir(parents=True, exist_ok=True)
    resolve_path("output_shorts_dir").mkdir(parents=True, exist_ok=True)
    queue_root = (cfg.get("queue") or {}).get("root") or "queue"
    q = Path(queue_root) if Path(queue_root).is_absolute() else project_root() / queue_root
    for sub in ("pending", "rendering", "done", "failed"):
        (q / sub).mkdir(parents=True, exist_ok=True)


def get_logger(name: str = "video-agent") -> logging.Logger:
    global _LOGGER
    if _LOGGER is not None:
        return logging.getLogger(name)

    ensure_dirs()
    cfg = get_config()
    log_cfg = cfg.get("logging") or {}
    level = getattr(logging, str(log_cfg.get("level") or "INFO").upper(), logging.INFO)
    logs_dir = resolve_path("logs_dir")
    main_log = logs_dir / str(log_cfg.get("main_log") or "agent.log")

    root = logging.getLogger("video-agent")
    root.setLevel(level)
    if not root.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        fh = logging.FileHandler(main_log, encoding="utf-8")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        root.addHandler(fh)
        root.addHandler(sh)
    _LOGGER = root
    return logging.getLogger(name)


def log_error(context: str, exc: BaseException) -> None:
    """Append to logs/error.log without crashing."""
    ensure_dirs()
    err_log = resolve_path("logs_dir") / str((get_config().get("logging") or {}).get("error_log") or "error.log")
    ts = datetime.now(timezone.utc).isoformat()
    blob = f"\n[{ts}] {context}\n{exc!r}\n{traceback.format_exc()}\n"
    try:
        with err_log.open("a", encoding="utf-8") as fh:
            fh.write(blob)
    except OSError:
        pass
    get_logger().error("%s: %s", context, exc)


def run_cmd(
    cmd: list[str],
    *,
    timeout: int | None = 3600,
    capture: bool = True,
    log_level: int = logging.DEBUG,
) -> subprocess.CompletedProcess[str]:
    log = get_logger("video-agent.cmd")
    log.log(log_level, "run: %s", " ".join(cmd))
    return subprocess.run(
        cmd,
        capture_output=capture,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_ffmpeg(cmd: list[str], *, timeout: int | None = 3600) -> subprocess.CompletedProcess[str]:
    """Run ffmpeg/ffprobe and always log the full command to agent.log at INFO."""
    return run_cmd(cmd, timeout=timeout, log_level=logging.INFO)


def resolve_music_dir() -> Path:
    cfg = get_config()
    rel = (cfg.get("music") or {}).get("music_dir") or "music"
    p = Path(rel)
    return p if p.is_absolute() else project_root() / p


def render_settings() -> dict[str, Any]:
    """Merged render + ffmpeg encoding settings."""
    cfg = get_config()
    base = dict(cfg.get("ffmpeg") or {})
    base.update(cfg.get("render") or {})
    return base


def ffmpeg_bin() -> str:
    return render_settings().get("ffmpeg_bin") or (get_config().get("ffmpeg") or {}).get("ffmpeg_bin") or "ffmpeg"


def ffprobe_bin() -> str:
    return render_settings().get("ffprobe_bin") or (get_config().get("ffmpeg") or {}).get("ffprobe_bin") or "ffprobe"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_stem(path: Path) -> str:
    stem = path.stem
    out = []
    for ch in stem:
        if ch.isalnum() or ch in "-_":
            out.append(ch)
        else:
            out.append("_")
    return "".join(out).strip("_") or "clip"
