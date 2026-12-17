"""OCR on sampled frames via OCR_BACKEND (tesseract wrap)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from driving_intelligence.backends import ocr_image


def analyze_ocr(frames: list[dict[str, Any]], *, max_frames: int = 12) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    used = 0
    # Prefer frames near mid and later (more signage than sky)
    ordered = list(frames)
    if len(ordered) > max_frames:
        step = max(1, len(ordered) // max_frames)
        ordered = ordered[::step][:max_frames]
    for fr in ordered:
        fp = Path(str(fr.get("frame_path") or ""))
        if not fp.is_file():
            continue
        rec = ocr_image(fp)
        rec["timestamp_sec"] = fr.get("timestamp_sec")
        rec["frame_path"] = str(fp)
        if rec.get("text"):
            out.append(rec)
        used += 1
    return out


def collect_texts(ocr_rows: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    texts: list[str] = []
    signs: list[str] = []
    for r in ocr_rows:
        t = str(r.get("text") or "").strip()
        if t:
            texts.append(t[:200])
        for n in r.get("normalized") or []:
            if isinstance(n, dict):
                nt = n.get("normalized_text")
                if nt:
                    signs.append(str(nt))
    return texts, signs
