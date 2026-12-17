"""Profile-aware configuration package.

Public API:
    load_profile(name) -> flat cfg dict (base settings + the named profile)
    resolve_paths(cfg, input_video, work_dir=None, output_dir=None)
    ensure_dirs(cfg)
    validate(cfg, require_comfyui=True)
    output_resolution(cfg)
    available_profiles() -> list[str]

A `cfg` dict is the single source of truth passed into every pipeline stage.
"""

from __future__ import annotations

import glob
import importlib
import os

from . import base
from .base import (  # re-exported convenience helpers
    comfyui_reachable,
    ensure_dirs,
    model_paths,
    output_resolution,
    resolve_paths,
    validate,
)

__all__ = [
    "load_profile",
    "available_profiles",
    "resolve_paths",
    "ensure_dirs",
    "validate",
    "output_resolution",
    "comfyui_reachable",
    "model_paths",
]


def available_profiles() -> list[str]:
    """Discover profile names from config/profile_*.py files."""
    here = os.path.dirname(os.path.abspath(__file__))
    names = []
    for path in sorted(glob.glob(os.path.join(here, "profile_*.py"))):
        stem = os.path.splitext(os.path.basename(path))[0]
        names.append(stem[len("profile_"):])
    return names


def load_profile(name: str) -> dict:
    """Load a style profile and merge it onto the base settings.

    Returns a single flat dict containing every UPPERCASE setting plus the
    resolved ComfyUI sampler (SAMPLER_NAME / SCHEDULER) and the PROFILE name.
    Raises ValueError with a clear message if the profile does not exist.
    """
    key = (name or "").lower().strip()
    try:
        module = importlib.import_module(f"{__name__}.profile_{key}")
    except ImportError as exc:
        avail = ", ".join(available_profiles()) or "(none found)"
        raise ValueError(
            f"Unknown profile {name!r}. Available profiles: {avail}"
        ) from exc

    cfg = base.base_dict()
    for attr in dir(module):
        if attr.isupper() and not attr.startswith("_"):
            cfg[attr] = getattr(module, attr)
    cfg["PROFILE"] = key

    # Normalize multi-line prompt blocks into single clean lines.
    for prompt_key in ("POSITIVE_PROMPT", "NEGATIVE_PROMPT"):
        if isinstance(cfg.get(prompt_key), str):
            cfg[prompt_key] = " ".join(cfg[prompt_key].split())

    # Resolve friendly sampler name -> ComfyUI (sampler_name, scheduler).
    sampler_name, scheduler = base.resolve_sampler(cfg.get("SAMPLER", "euler_a"))
    cfg["SAMPLER_NAME"] = sampler_name
    cfg["SCHEDULER"] = scheduler

    return cfg
