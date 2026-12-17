"""Visual detections: path heuristics + optional OCR (tesseract if present)."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.geo.ocr_normalize import normalize_ocr_text
from stateverge.geo.understanding_bridge import path_detections

# Tesseract's plain stdout mode returns whatever glyphs it guessed with no quality
# signal attached -- on dark/blurry/textureless dashcam frames it happily
# hallucinates full lines of noise ("Xe ey SSG AN ae Ae...") that coincidentally
# match the route/street regexes downstream. TSV mode exposes tesseract's own
# per-word confidence so we can drop the guesses it isn't sure about, and we
# additionally require the surviving text to look like plausible signage
# (mostly letters/digits, not stray symbol noise) before it goes anywhere near
# the gazetteer or regex matching.
_MIN_WORD_CONF = 60
_MIN_CLEAN_TEXT_RATIO = 0.75


def _looks_like_real_text(text: str) -> bool:
    if len(text) < 3:
        return False
    clean = sum(1 for c in text if c.isalnum() or c.isspace())
    return (clean / len(text)) >= _MIN_CLEAN_TEXT_RATIO


def _tesseract_ocr(frame: Path) -> str:
    exe = shutil.which("tesseract")
    if not exe or not frame.is_file():
        return ""
    try:
        r = subprocess.run(
            [exe, str(frame), "stdout", "-l", "eng", "--psm", "6", "tsv"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        words: list[str] = []
        for line in (r.stdout or "").splitlines()[1:]:  # skip TSV header
            cols = line.split("\t")
            if len(cols) < 12:
                continue
            try:
                conf = float(cols[10])
            except ValueError:
                continue
            word = cols[11].strip()
            if word and conf >= _MIN_WORD_CONF:
                words.append(word)
        text = re.sub(r"\s+", " ", " ".join(words)).strip()
        return text if _looks_like_real_text(text) else ""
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
