"""Audio plan — Long channel defaults (music preferred unless overridden)."""

from __future__ import annotations

from typing import Any

from stateverge.editor.config import load_editor_config


def build_audio_plan(
    *,
    original_duration: float,
    timeline_duration: float,
    cfg: dict[str, Any] | None = None,
    force_mode: str | None = None,
) -> dict[str, Any]:
    cfg = cfg or load_editor_config()
    audio_cfg = cfg.get("audio") or {}
    prefer_music = bool(audio_cfg.get("prefer_music", True))
    mode = force_mode or ("music" if prefer_music else "original")
    return {
        "mode": mode,  # music | original | mix
        "strip_original_audio": mode == "music",
        "music_timeline_independent": True,
        "music_restart_on_cut": False,
        "loudness_lufs": float(audio_cfg.get("loudness_lufs", -14)),
        "avoid_cut_pop": bool(audio_cfg.get("avoid_cut_pop", True)),
        "checks": {
            "clipping": "DETECT_AT_RENDER",
            "wind_noise": "NOT_AVAILABLE",
            "sudden_loud": "DETECT_AT_RENDER",
            "audio_discontinuity": "SOFTEN_AT_CUTS",
        },
        "source_duration_sec": round(original_duration, 2),
        "program_duration_sec": round(timeline_duration, 2),
        "note": "Follows StateVerge Long default: delete original + bed music unless user overrides",
    }
