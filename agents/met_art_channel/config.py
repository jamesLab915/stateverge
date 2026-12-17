"""Config + paths + .env loading for the 名画 channel."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(os.environ.get("STATEVERGE_ROOT", Path.home() / "StateVerge")).expanduser().resolve()
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "met_art_channel.json"
OPENAI_KEY_FILE = REPO_ROOT / ".secrets" / "openai" / "openai_api_key"

DEFAULTS: dict[str, Any] = {
    "channel_name": "StateVerge 名画",
    "channel_tagline": "世界名画 · 一画一故事",
    "language": "zh",
    "narration_target_chars": 380,
    "openai_model": "gpt-4o-mini",
    "tts_provider": "auto",
    "say_voice": "Tingting",
    "say_rate": 180,
    "mode": "long",
    "longform_sections": 8,
    "longform_section_chars": 380,
    "longform_image_pool": 6,
    "intro_seconds": 5,
    "outro_seconds": 10,
    "subscribe_cta": "喜欢就订阅《名作背后》，每周二、周五更新",
    "output_width": 1920,
    "output_height": 1080,
    "fps": 30,
    "tail_seconds": 1.8,
    "min_duration_seconds": 12,
    "kenburns_zoom": 0.12,
    "fit_mode": "blur_pad",
    "burn_subtitles": True,
    "font_path": "/Library/Fonts/Arial Unicode.ttf",
    "title_font_path": "/System/Library/Fonts/STHeiti Medium.ttc",
    "subtitle_font_name": "Arial Unicode MS",
    "subtitle_font_size": 52,
    "subtitle_margin_v": 90,
    "subtitle_fonts_dir": "/Library/Fonts",
    "work_dir": "data/met_art_channel/work",
    "deliverables_dir": "output/met_art_channel/published",
    "met_search_limit": 16,
    "met_rate_limit_sec": 0.25,
    "image_target_long_edge": 2400,
    "tts_max_chars": 2500,
}


def load_dotenv(root: Path = REPO_ROOT) -> None:
    """Populate os.environ from .env (does not override already-set vars)."""
    p = root / ".env"
    if not p.is_file():
        return
    try:
        from dotenv import load_dotenv as _ld  # type: ignore[import-not-found]

        _ld(p, override=False)
        return
    except ImportError:
        pass
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        if k and k not in os.environ:
            os.environ[k] = v


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg = dict(DEFAULTS)
    cfg_path = (path or DEFAULT_CONFIG_PATH).expanduser()
    if cfg_path.is_file():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8")) or {}
            cfg.update({k: v for k, v in data.items() if v is not None})
        except (OSError, json.JSONDecodeError):
            pass
    # env override for the OpenAI model is convenient
    env_model = (os.environ.get("OPENAI_MODEL") or "").strip()
    if env_model:
        cfg["openai_model"] = env_model
    return cfg


def resolve_openai_api_key() -> str | None:
    env = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if env:
        return env
    for p in (OPENAI_KEY_FILE, Path.home() / "StateVerge" / ".secrets" / "openai" / "openai_api_key"):
        try:
            if p.is_file():
                raw = p.read_text(encoding="utf-8").strip()
                if raw:
                    return raw
        except OSError:
            continue
    return None


def slugify(text: str, *, fallback: str = "artwork") -> str:
    """ASCII slug; for non-latin input callers should pass an English title."""
    norm = unicodedata.normalize("NFKD", text or "")
    ascii_only = norm.encode("ascii", "ignore").decode("ascii")
    ascii_only = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_only).strip("-").lower()
    if ascii_only:
        return ascii_only[:60]
    # non-latin only: derive a stable short hash so the slug is filesystem-safe
    import hashlib

    h = hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:8]
    return f"{fallback}-{h}"


def work_dir(cfg: dict[str, Any], slug: str) -> Path:
    return (REPO_ROOT / str(cfg["work_dir"]) / slug).resolve()


def deliverables_dir(cfg: dict[str, Any], slug: str) -> Path:
    return (REPO_ROOT / str(cfg["deliverables_dir"]) / slug).resolve()
