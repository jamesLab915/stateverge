"""Configuration loading: config.yaml + .env + CLI overrides -> a Config object.

Precedence (highest wins):
    1. CLI overrides (passed to load_config as kwargs)
    2. Environment variables (.env / real env, SV_ANIME_* keys)
    3. config.yaml defaults

The resulting `Config` is a thin, attribute-friendly wrapper over nested
dicts with all storage paths resolved to absolutes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - dotenv is optional at runtime
    def load_dotenv(*_a, **_k):  # type: ignore
        return False

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_YAML = os.path.join(_PROJECT_ROOT, "config.yaml")

# Environment variable -> (yaml dotted path, caster).
_ENV_MAP = {
    "SV_ANIME_ROOT": ("storage.root", str),
    "SV_ANIME_COMFY_URL": ("comfy.url", str),
    "SV_ANIME_EXTRACT_FPS": ("extract.fps", float),
    "SV_ANIME_TARGET_FPS": ("rife.target_fps", int),
    "SV_ANIME_RIFE_MODE": ("rife.mode", str),
    "SV_ANIME_RIFE_BINARY": ("rife.binary", str),
    "SV_ANIME_WORKERS": ("runtime.workers", int),
    "SV_ANIME_CLEANUP_TEMP": ("runtime.cleanup_temp", lambda v: str(v).lower() in ("1", "true", "yes")),
    "SV_ANIME_DRY_RUN": ("runtime.dry_run", lambda v: str(v).lower() in ("1", "true", "yes")),
}


def _set_path(d: dict, dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    cur = d
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value


def _get_path(d: dict, dotted: str, default=None):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


@dataclass
class Config:
    raw: dict = field(default_factory=dict)
    project_root: str = _PROJECT_ROOT

    # ---- generic access -------------------------------------------------
    def get(self, dotted: str, default=None):
        return _get_path(self.raw, dotted, default)

    # ---- storage paths (all absolute) -----------------------------------
    @property
    def root(self) -> str:
        return os.path.abspath(os.path.expanduser(self.get("storage.root")))

    def _store(self, key: str) -> str:
        sub = self.get(f"storage.{key}")
        return sub if os.path.isabs(sub) else os.path.join(self.root, sub)

    @property
    def queue_dir(self) -> str: return self._store("queue")
    @property
    def frames_dir(self) -> str: return self._store("frames")
    @property
    def stylized_dir(self) -> str: return self._store("stylized")
    @property
    def rife_dir(self) -> str: return self._store("rife")
    @property
    def output_dir(self) -> str: return self._store("output")
    @property
    def logs_dir(self) -> str: return self._store("logs")

    @property
    def workflow_path(self) -> str:
        wf = self.get("comfy.workflow")
        return wf if os.path.isabs(wf) else os.path.join(self.project_root, wf)

    @property
    def dry_run(self) -> bool:
        return bool(self.get("runtime.dry_run", False))

    def all_dirs(self) -> list[str]:
        return [
            self.queue_dir, self.frames_dir, self.stylized_dir,
            self.rife_dir, self.output_dir, self.logs_dir,
        ]

    def ensure_dirs(self) -> None:
        for d in self.all_dirs():
            os.makedirs(d, exist_ok=True)

    # Per-job working sub-directories (named after the video stem).
    def job_frames(self, job: str) -> str: return os.path.join(self.frames_dir, job)
    def job_stylized(self, job: str) -> str: return os.path.join(self.stylized_dir, job)
    def job_rife(self, job: str) -> str: return os.path.join(self.rife_dir, job)
    def job_output(self, job: str) -> str: return os.path.join(self.output_dir, f"{job}_anime.mp4")


def load_config(yaml_path: str | None = None, overrides: dict | None = None) -> Config:
    """Build the Config from yaml + env + overrides.

    `overrides` is a flat dict of dotted paths (e.g. {"extract.fps": 6}).
    """
    load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))

    path = yaml_path or _DEFAULT_YAML
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    # Layer 2: environment variables.
    for env_key, (dotted, cast) in _ENV_MAP.items():
        if env_key in os.environ and os.environ[env_key] != "":
            try:
                _set_path(data, dotted, cast(os.environ[env_key]))
            except (ValueError, TypeError):
                pass

    # Layer 1: explicit overrides (CLI).
    for dotted, value in (overrides or {}).items():
        if value is not None:
            _set_path(data, dotted, value)

    # Normalize multi-line prompts to clean single lines.
    for key in ("prompt.positive", "prompt.negative"):
        val = _get_path(data, key)
        if isinstance(val, str):
            _set_path(data, key, " ".join(val.split()))

    return Config(raw=data)
