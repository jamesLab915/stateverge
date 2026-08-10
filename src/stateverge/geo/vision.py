"""Visual detections: path heuristics + optional OCR (tesseract if present)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.geo.ocr_normalize import normalize_ocr_text
from stateverge.geo.understanding_bridge import path_detections


def _tesseract_ocr(frame: Path) -> str:
    exe = shutil.which("tesseract")
    if not exe or not frame.is_file():
        return ""
    try:
        r = subprocess.run(
            [exe, str(frame), "stdout", "-l", "eng", "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return (r.stdout or "").strip()
    except Exception:
        return ""


def detect_from_frames(
    asset_id: str,
    frames: list[dict[str, Any]],
    *,
    source_path: Path,
    enable_ocr: bool = True,
) -> list[dict[str, Any]]:
    dets: list[dict[str, Any]] = []
    # path/filename evidence (weak–medium)
    dets.extend(path_detections(asset_id, source_path))

    for fr in frames:
        ts = float(fr.get("timestamp_sec") or 0)
        fp = Path(str(fr.get("frame_path") or ""))
        if enable_ocr and fp.is_file():
            raw = _tesseract_ocr(fp)
            if raw:
                norm = normalize_ocr_text(raw)
                if norm.get("confidence", 0) >= 0.45:
                    dets.append(
                        {
                            "asset_id": asset_id,
                            "timestamp_sec": ts,
                            "detection_type": norm.get("detection_type") or "street_sign",
                            "raw_text": raw[:500],
                            "normalized_text": norm.get("normalized_text"),
                            "confidence": float(norm.get("confidence") or 0.45),
                            "frame_path": str(fp),
                            "model": "tesseract",
                            "metadata": {"candidates": norm.get("candidates") or []},
                        }
                    )
    return dets
