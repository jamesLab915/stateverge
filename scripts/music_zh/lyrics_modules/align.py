from __future__ import annotations

import re
import warnings
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config
from stateverge_music.lyrics_catalog import catalog_to_plain_text, compact_zh
from stateverge_music.transcribe import _cues_from_words, _write_srt


def _model_size() -> str:
    cfg = load_config()
    return str(cfg.get("whisper_model_size") or "medium")


def _lang() -> str:
    cfg = load_config()
    return str(cfg.get("whisper_language") or "zh")


def align_catalog_to_srt(
    audio_path: Path,
    catalog_lyrics: str,
    srt_path: Path,
    *,
    log: list[str] | None = None,
) -> dict[str, Any]:
    """Force-align catalog lyrics to audio via stable-ts; write SRT cues."""
    log = log or []
    plain = catalog_to_plain_text(catalog_lyrics).strip()
    if not plain:
        return {"ok": False, "error": "catalog_empty"}

    lang = _lang()
    model_size = _model_size()

    try:
        import stable_whisper  # type: ignore
    except ImportError as exc:
        log.append(f"stable_ts_unavailable:{exc!r}")
        return {"ok": False, "error": "stable_ts_unavailable"}

    try:
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            model = stable_whisper.load_model(model_size)
            result = model.align(str(audio_path), plain, language=lang, regroup=False)
            warn_msgs = [str(w.message) for w in warnings.catchwarnings() if "Failed to align" in str(w.message)]
    except Exception as exc:
        log.append(f"align_failed:{exc!r}")
        return {"ok": False, "error": "align_failed"}

    word_items: list[tuple[float, float, str]] = []
    for seg in result.segments or []:
        for w in seg.words or []:
            token = re.sub(r"\s+", "", str(getattr(w, "word", "") or ""))
            if not token:
                continue
            start = float(getattr(w, "start", 0.0) or 0.0)
            end = float(getattr(w, "end", start) or start)
            if end <= start:
                end = start + 0.08
            word_items.append((start, end, token))

    if len(word_items) < 12:
        log.append(f"align_too_few_words={len(word_items)}")
        return {"ok": False, "error": "align_too_few_words", "word_count": len(word_items)}

    cues = _cues_from_words(word_items, lang=lang)
    if len(cues) < 8:
        log.append(f"align_too_few_cues={len(cues)}")
        return {"ok": False, "error": "align_too_few_cues", "cue_count": len(cues)}

    _write_srt(cues, srt_path)
    coverage = cues[-1][1]
    first_start = cues[0][0]
    failed_tail = 0
    for msg in warn_msgs:
        m = re.search(r"Failed to align the last (\d+)/(\d+) words", msg)
        if m:
            failed_tail = int(m.group(1))

    log.append(
        f"align_backend=stable_ts model={model_size} words={len(word_items)} "
        f"cues={len(cues)} coverage_end={coverage:.1f}s first={first_start:.1f}s "
        f"failed_tail_words={failed_tail}"
    )
    return {
        "ok": True,
        "word_count": len(word_items),
        "cue_count": len(cues),
        "coverage_end": coverage,
        "first_start": first_start,
        "failed_tail_words": failed_tail,
    }
