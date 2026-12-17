"""Lyrics SRT — ASR/align + instrumental skip (Public Domain Classic)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from stateverge_music.align import align_catalog_to_srt
from stateverge_music.artist import catalog_skip_lyrics
from stateverge_music.config import load_config
from stateverge_music.lyrics import write_catalog_lyrics_srt
from stateverge_music.subtitles_qc import qc_lyrics_srt
from stateverge_music.transcribe import (
    catalog_asr_similarity,
    compact_text_from_srt,
    transcribe_to_srt,
)


def build_lyrics_srt(
    *,
    audio_path: Path,
    srt_path: Path,
    catalog_lyrics: str,
    audio_duration: float,
    log: list[str] | None = None,
) -> tuple[bool, str]:
    log = log or []
    cfg = load_config()
    album = audio_path.parent.name

    if catalog_skip_lyrics(album, audio_path.name):
        srt_path.parent.mkdir(parents=True, exist_ok=True)
        srt_path.write_text("", encoding="utf-8")
        log.append("lyrics_skipped_instrumental_catalog")
        return True, "instrumental"

    mode = str(cfg.get("lyrics_source") or "asr").lower()
    asr_backup = srt_path.parent / "lyrics_asr_backup.srt"

    if mode in ("catalog", "album", "album_catalog") and catalog_lyrics.strip():
        if write_catalog_lyrics_srt(catalog_lyrics, srt_path, duration_sec=audio_duration, log=log):
            ok, issues = qc_lyrics_srt(srt_path, audio_duration=audio_duration)
            if ok:
                return True, "catalog"
            log.append(f"catalog_qc_failed:{','.join(issues)}")
        mode = "asr"

    if mode == "asr" or not catalog_lyrics.strip():
        if transcribe_to_srt(audio_path, srt_path, initial_prompt="", log=log):
            ok, issues = qc_lyrics_srt(srt_path, audio_duration=audio_duration)
            if ok:
                return True, "asr"
            log.append(f"asr_qc_failed:{','.join(issues)}")
            if cfg.get("lyrics_optional"):
                srt_path.write_text("", encoding="utf-8")
                log.append("lyrics_optional_empty_after_asr_qc")
                return True, "none"
            return True, "asr"
        if cfg.get("lyrics_optional"):
            srt_path.write_text("", encoding="utf-8")
            log.append("lyrics_optional_empty_asr_failed")
            return True, "none"
        return False, "asr"

    if not transcribe_to_srt(audio_path, asr_backup, initial_prompt="", log=log):
        if cfg.get("lyrics_optional"):
            srt_path.write_text("", encoding="utf-8")
            return True, "none"
        return False, "asr"

    sim = catalog_asr_similarity(catalog_lyrics, compact_text_from_srt(asr_backup))
    threshold = float(cfg.get("align_min_similarity") or 0.32)
    log.append(f"catalog_asr_similarity={sim:.3f} threshold={threshold:.3f}")

    aligned = False
    source = "asr"
    if sim >= threshold:
        align_res = align_catalog_to_srt(audio_path, catalog_lyrics, srt_path, log=log)
        max_fail = int(cfg.get("align_max_failed_tail_words") or 48)
        failed_tail = int(align_res.get("failed_tail_words") or 0)
        if align_res.get("ok") and failed_tail <= max_fail:
            ok, issues = qc_lyrics_srt(srt_path, audio_duration=audio_duration)
            if ok:
                aligned = True
                source = "align"
            else:
                log.append(f"align_qc_failed:{','.join(issues)}")
        else:
            log.append(f"align_rejected failed_tail={failed_tail} max={max_fail}")

    if not aligned:
        shutil.copyfile(asr_backup, srt_path)
        ok, issues = qc_lyrics_srt(srt_path, audio_duration=audio_duration)
        if not ok:
            log.append(f"asr_fallback_qc_warn:{','.join(issues)}")
        source = "asr"

    try:
        asr_backup.unlink(missing_ok=True)
    except OSError:
        pass
    return True, source
