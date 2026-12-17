"""Pluggable AI backends. Upper layers never import a vendor SDK directly."""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
from typing import Any

from driving_intelligence.config import load_config
from driving_intelligence.schemas import NOT_AVAILABLE


class BackendResult(dict):
    @property
    def available(self) -> bool:
        return self.get("status") not in ("DISABLED", "NOT_AVAILABLE", "UNAVAILABLE")


def _cfg_backend(name: str, default: str) -> str:
    cfg = load_config()
    return str((cfg.get("backends") or {}).get(name) or default).lower()


# ----- VISION -----
def vision_analyze_frame(frame: Path) -> dict[str, Any]:
    """Local Pillow quality. Never requires a downloaded VLM."""
    mode = _cfg_backend("VISION_BACKEND", "local")
    if mode in ("disabled", "none"):
        return {"status": "DISABLED", "backend": "VISION_BACKEND", "mode": mode}
    try:
        from stateverge.editor.visual_quality import analyze_frame_quality

        q = analyze_frame_quality(frame)
        q["status"] = "OK"
        q["backend"] = "VISION_BACKEND"
        q["mode"] = "local_pillow"
        return q
    except Exception as exc:
        return {"status": "NOT_AVAILABLE", "backend": "VISION_BACKEND", "error": repr(exc)}


# ----- VLM -----
def vlm_describe(frame: Path | None = None, prompt: str = "") -> dict[str, Any]:
    mode = _cfg_backend("VLM_BACKEND", "disabled")
    if mode in ("disabled", "none", "local"):
        return {
            "status": "DISABLED",
            "backend": "VLM_BACKEND",
            "mode": mode,
            "text": None,
            "note": "VLM not enabled for M1 MVP; description comes from quality+geo+OCR heuristics",
        }
    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        return {"status": "UNAVAILABLE", "backend": "VLM_BACKEND", "mode": mode, "text": None}
    return {
        "status": "NOT_AVAILABLE",
        "backend": "VLM_BACKEND",
        "mode": mode,
        "text": None,
        "note": "API path reserved; not called in MVP to avoid spend/hallucination",
    }


# ----- OCR -----
def ocr_image(frame: Path) -> dict[str, Any]:
    mode = _cfg_backend("OCR_BACKEND", "tesseract")
    if mode in ("disabled", "none"):
        return {"status": "DISABLED", "backend": "OCR_BACKEND", "text": "", "normalized": []}
    try:
        from stateverge.geo.vision import _tesseract_ocr
        from stateverge.geo.ocr_normalize import normalize_ocr_text

        raw = _tesseract_ocr(frame)
        if not raw:
            return {"status": "OK", "backend": "OCR_BACKEND", "mode": "tesseract", "text": "", "normalized": []}
        norm = normalize_ocr_text(raw)
        return {
            "status": "OK",
            "backend": "OCR_BACKEND",
            "mode": "tesseract",
            "text": raw[:500],
            "normalized": [norm] if norm else [],
            "confidence": float(norm.get("confidence") or 0) if isinstance(norm, dict) else 0.0,
        }
    except Exception as exc:
        return {"status": "NOT_AVAILABLE", "backend": "OCR_BACKEND", "error": repr(exc), "text": ""}


# ----- TTS -----
def tts_speak(text: str, dest: Path | None = None) -> dict[str, Any]:
    mode = _cfg_backend("TTS_BACKEND", "disabled")
    if mode in ("disabled", "none"):
        return {"status": "DISABLED", "backend": "TTS_BACKEND", "mode": "DISABLED", "audio_path": None}
    if mode == "local":
        return {"status": "NOT_AVAILABLE", "backend": "TTS_BACKEND", "mode": "LOCAL", "audio_path": None}
    return {"status": "NOT_AVAILABLE", "backend": "TTS_BACKEND", "mode": "API", "audio_path": None}


# ----- EMBEDDING -----
def embed_scene(scene: dict[str, Any]) -> dict[str, Any]:
    mode = _cfg_backend("EMBEDDING_BACKEND", "feature_hash")
    vec = _feature_vector(scene)
    sid = str(scene.get("scene_id") or "unknown")
    eid = hashlib.sha1(f"{sid}:{mode}".encode()).hexdigest()[:16]
    return {
        "status": "OK",
        "backend": "EMBEDDING_BACKEND",
        "mode": mode,
        "embedding_id": eid,
        "dim": len(vec),
        "vector": vec,
        "note": "deterministic feature hash — not a downloaded transformer",
    }


def _feature_vector(scene: dict[str, Any]) -> list[float]:
    def n(key: str, lo: float, hi: float) -> float:
        v = scene.get(key)
        if v is None:
            return 0.0
        try:
            x = float(v)
        except (TypeError, ValueError):
            return 0.0
        if hi == lo:
            return 0.0
        return max(0.0, min(1.0, (x - lo) / (hi - lo)))

    lat = scene.get("latitude")
    lon = scene.get("longitude")
    lat_n = 0.0 if lat is None else (float(lat) + 90) / 180
    lon_n = 0.0 if lon is None else (float(lon) + 180) / 360
    blob = " ".join(
        [
            str(scene.get("road_name") or ""),
            str(scene.get("borough") or ""),
            str(scene.get("scene_description") or ""),
            " ".join(scene.get("ocr_text") or []),
            " ".join(scene.get("landmarks") or []),
        ]
    ).lower()
    h = hashlib.sha256(blob.encode("utf-8", errors="ignore")).digest()
    text_dims = [b / 255.0 for b in h[:8]]
    rain = 1.0 if scene.get("rain") else 0.0
    night = 1.0 if str(scene.get("day_night") or "").lower() in ("night", "dusk") else 0.0
    vec = [
        n("visual_quality", 0, 100),
        n("sharpness", 0, 100),
        n("exposure", 0, 100),
        n("interestingness_score", 0, 1),
        n("tourism_value", 0, 1),
        n("route_value", 0, 1),
        lat_n,
        lon_n,
        rain,
        night,
        1.0 if scene.get("bridge") else 0.0,
        1.0 if scene.get("tunnel") else 0.0,
        n("start_time", 0, 7200),
        n("duration", 0, 180),
        *text_dims,
    ]
    # l2 normalize
    s = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [round(x / s, 6) for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    return sum(a[i] * b[i] for i in range(n))
