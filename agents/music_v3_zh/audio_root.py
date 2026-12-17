"""Resolve writable Suno audio root for StateVerge Music 国语 v3."""
from __future__ import annotations

import json
import os
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
CONFIG = _REPO / "config" / "stateverge_music_v3_zh.json"


def _candidates() -> list[Path]:
    primary = os.environ.get("STATEVERGE_ZH_AUDIO_ROOT", "").strip()
    fallback = os.environ.get("STATEVERGE_ZH_AUDIO_ROOT_FALLBACK", "").strip()
    out: list[Path] = []
    if primary:
        out.append(Path(primary).expanduser())
    if fallback:
        out.append(Path(fallback).expanduser())
    if CONFIG.is_file():
        try:
            cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
            for key in ("audio_root", "audio_root_fallback"):
                raw = str(cfg.get(key) or "").strip()
                if raw:
                    p = Path(raw).expanduser()
                    if p not in out:
                        out.append(p)
        except (OSError, json.JSONDecodeError):
            pass
    for p in (
        Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh"),
        Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh"),
    ):
        if p not in out:
            out.append(p)
    return out


def resolve_zh_audio_root(*, verbose: bool = False) -> Path:
    for root in _candidates():
        try:
            root.mkdir(parents=True, exist_ok=True)
            probe = root / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            if verbose:
                print(f"zh_audio_root={root}", flush=True)
            return root
        except OSError:
            continue
    raise OSError("no writable zh audio root among: " + ", ".join(str(p) for p in _candidates()))
