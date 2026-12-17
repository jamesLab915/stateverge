"""Lyrics timing via faster-whisper ASR on the music track."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.lyrics_loader import LyricCue, _parse_srt, find_lyrics_for_music

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
_LOG = logging.getLogger("agents.lyrics_asr")

# Reuse loaded model across batch prefetch (medium is heavy).
_WHISPER_MODEL: Any = None
_WHISPER_MODEL_SIZE: str | None = None


def _music_fingerprint(music_file: Path) -> str:
    p = music_file.expanduser().resolve()
    try:
        st = p.stat()
        blob = f"{p}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        blob = str(p)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


def _asr_cache_path(music_file: Path, cfg: dict[str, Any]) -> Path:
    cache = Path(str(cfg.get("cache_dir") or ".")) / "lyrics_asr"
    cache.mkdir(parents=True, exist_ok=True)
    return cache / f"{_music_fingerprint(music_file)}.json"


def _extract_wav(music_file: Path, wav_path: Path) -> None:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(music_file),
            "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le",
            str(wav_path),
        ],
        check=True,
    )


def _norm_align(text: str) -> str:
    """Normalize for fuzzy lyric ↔ ASR alignment (EN + CJK)."""
    out: list[str] = []
    for ch in text.lower():
        if ch.isalnum() or "\u4e00" <= ch <= "\u9fff":
            out.append(ch)
    return "".join(out)


def _get_whisper_model(model_size: str) -> Any:
    global _WHISPER_MODEL, _WHISPER_MODEL_SIZE
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper not installed. Run: pip install faster-whisper"
        ) from exc
    if _WHISPER_MODEL is None or _WHISPER_MODEL_SIZE != model_size:
        _LOG.info("loading faster-whisper model=%s", model_size)
        _WHISPER_MODEL = WhisperModel(model_size, device="auto", compute_type="auto")
        _WHISPER_MODEL_SIZE = model_size
    return _WHISPER_MODEL


def _transcribe(
    wav: Path,
    *,
    model_size: str,
    language: str | None,
    initial_prompt: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    model = _get_whisper_model(model_size)
    kwargs: dict[str, Any] = {
        "task": "transcribe",
        "vad_filter": True,
        "word_timestamps": True,
    }
    if language:
        kwargs["language"] = language
    if initial_prompt:
        kwargs["initial_prompt"] = initial_prompt

    segments_iter, info = model.transcribe(str(wav), **kwargs)
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    for seg in segments_iter:
        text = (seg.text or "").strip()
        if not text:
            continue
        seg_d = {"start": float(seg.start), "end": float(seg.end), "text": text}
        segments.append(seg_d)
        if getattr(seg, "words", None):
            for w in seg.words:
                wt = (w.word or "").strip()
                if wt:
                    words.append({
                        "start": float(w.start),
                        "end": float(w.end),
                        "text": wt,
                    })
        else:
            words.append({"start": seg_d["start"], "end": seg_d["end"], "text": text})

    if not segments:
        raise RuntimeError("ASR produced no segments")
    _LOG.info(
        "ASR done: %s segments=%d lang=%s dur=%.1fs",
        wav.name,
        len(segments),
        getattr(info, "language", "?"),
        getattr(info, "duration", 0) or 0,
    )
    return segments, words


def _cache_payload(
    *,
    music_file: Path,
    model_size: str,
    segments: list[dict[str, Any]],
    words: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "model": model_size,
        "music_file": str(music_file),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "segment_count": len(segments),
        "word_count": len(words),
        "segments": segments,
        "words": words,
    }


def _read_cache(cache_path: Path, *, expected_model: str) -> dict[str, Any] | None:
    if not cache_path.is_file():
        return None
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not data.get("segments"):
        return None
    cached_model = str(data.get("model") or "")
    if cached_model and cached_model != expected_model:
        return None
    return data


def is_asr_cached(music_file: Path, cfg: dict[str, Any]) -> bool:
    model_size = str(cfg.get("lyrics_asr_model") or "medium")
    return _read_cache(_asr_cache_path(music_file, cfg), expected_model=model_size) is not None


def transcribe_and_cache(
    music_file: Path,
    cfg: dict[str, Any],
    *,
    refresh: bool = False,
) -> dict[str, Any]:
    """Run ASR once and write cache JSON. Returns status dict."""
    music_file = music_file.expanduser().resolve()
    model_size = str(cfg.get("lyrics_asr_model") or "medium")
    language = cfg.get("lyrics_asr_language")
    if language in ("null", "auto", ""):
        language = None
    prompt = cfg.get("lyrics_asr_initial_prompt")
    cache_path = _asr_cache_path(music_file, cfg)

    if not refresh:
        cached = _read_cache(cache_path, expected_model=model_size)
        if cached:
            return {
                "status": "cached",
                "music_file": str(music_file),
                "cache": str(cache_path),
                "segment_count": len(cached.get("segments") or []),
            }

    work = Path(str(cfg.get("cache_dir") or ".")) / "lyrics_asr" / "wav"
    wav = work / f"{_music_fingerprint(music_file)}.wav"
    _extract_wav(music_file, wav)
    segments, words = _transcribe(
        wav,
        model_size=model_size,
        language=language,
        initial_prompt=prompt,
    )
    payload = _cache_payload(
        music_file=music_file,
        model_size=model_size,
        segments=segments,
        words=words,
    )
    cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "status": "transcribed",
        "music_file": str(music_file),
        "cache": str(cache_path),
        "segment_count": len(segments),
        "word_count": len(words),
        "model": model_size,
    }


def prefetch_target_count(cfg: dict[str, Any]) -> int:
    days = int(cfg.get("lyrics_asr_prefetch_days") or 2)
    per_day = int(cfg.get("lyrics_asr_songs_per_day") or cfg.get("schedule_daily_limit") or 3)
    return max(1, days * per_day)


def prefetch_lyrics_asr(
    cfg: dict[str, Any],
    music_files: list[Path],
    *,
    refresh: bool = False,
    limit: int | None = None,
    target_uncached: int | None = None,
) -> dict[str, Any]:
    """
    Batch ASR prefetch for idle-time caching.
    Processes uncached tracks first; stops when target_uncached new caches are built or limit hit.
    """
    model_size = str(cfg.get("lyrics_asr_model") or "medium")
    uncached: list[Path] = []
    cached_n = 0
    for path in music_files:
        if refresh or not is_asr_cached(path, cfg):
            uncached.append(path)
        else:
            cached_n += 1

    goal = len(uncached) if target_uncached is None else target_uncached
    if limit is not None:
        goal = min(goal, limit)

    stats: dict[str, Any] = {
        "model": model_size,
        "total_tracks": len(music_files),
        "already_cached": cached_n,
        "uncached_total": len(uncached),
        "target_new": goal,
        "transcribed": 0,
        "skipped_cached": 0,
        "failed": 0,
        "errors": [],
        "results": [],
    }

    new_done = 0
    for path in uncached:
        if new_done >= goal:
            break
        try:
            res = transcribe_and_cache(path, cfg, refresh=refresh)
            stats["results"].append(res)
            if res["status"] == "transcribed":
                stats["transcribed"] += 1
                new_done += 1
                msg = f"[lyrics-asr-prefetch] {new_done}/{goal} {path.name}"
                _LOG.info(msg)
                print(msg, flush=True)
            else:
                stats["skipped_cached"] += 1
        except Exception as exc:
            stats["failed"] += 1
            stats["errors"].append({"music_file": str(path), "error": str(exc)})
            _LOG.error("prefetch failed %s: %s", path.name, exc)

    stats["cached_after"] = cached_n + stats["transcribed"]
    return stats


def _segments_to_cues(segments: list[dict[str, Any]]) -> list[LyricCue]:
    cues: list[LyricCue] = []
    for seg in segments:
        start = float(seg["start"])
        end = max(float(seg["end"]), start + 0.8)
        text = str(seg["text"]).strip()
        if text:
            cues.append(LyricCue(start=start, end=end, text=text))
    return cues


def _read_lyric_lines(path: Path | None, music_file: Path, cfg: dict[str, Any] | None) -> list[str]:
    if path and path.is_file():
        src = path
    else:
        found = find_lyrics_for_music(music_file, cfg=cfg)
        src = found
    if not src or not src.is_file():
        return []
    if src.suffix.lower() == ".txt":
        return [ln.strip() for ln in src.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if src.suffix.lower() == ".lrc":
        lines: list[str] = []
        for line in src.read_text(encoding="utf-8").splitlines():
            text = re.sub(r"\[[^\]]+\]", "", line).strip()
            if text:
                lines.append(text)
        return lines
    if src.suffix.lower() == ".srt":
        cues = _parse_srt(src.read_text(encoding="utf-8"))
        return [c.text.replace("\n", " ").strip() for c in cues if c.text.strip()]
    return []


def _align_lines_to_words(
    lyric_lines: list[str],
    words: list[dict[str, Any]],
) -> list[LyricCue]:
    if not words:
        return []

    word_norms = [_norm_align(w["text"]) for w in words]
    flat = "".join(word_norms)
    pos = 0
    cues: list[LyricCue] = []
    vocal_start = float(words[0]["start"])
    vocal_end = float(words[-1]["end"])
    total = sum(len(_norm_align(ln)) for ln in lyric_lines) or 1

    for line in lyric_lines:
        needle = _norm_align(line)
        if not needle:
            continue
        idx = flat.find(needle, pos)
        if idx < 0:
            # fuzzy: best substring match
            best_i, best_score = pos, -1
            limit = min(len(flat), pos + max(len(needle) * 4, 60))
            for i in range(pos, max(pos, limit - len(needle)) + 1):
                score = sum(
                    1 for a, b in zip(needle, flat[i : i + len(needle)]) if a == b
                )
                if score > best_score:
                    best_score = score
                    best_i = i
            idx = best_i

        # map char index in flat to word indices
        char_to_word: list[int] = []
        for wi, wn in enumerate(word_norms):
            char_to_word.extend([wi] * len(wn))

        end_idx = min(idx + len(needle), len(char_to_word))
        if end_idx <= idx or idx >= len(char_to_word):
            used = sum(len(_norm_align(c.text)) for c in cues)
            frac0 = used / total
            frac1 = (used + len(needle)) / total
            start_t = vocal_start + (vocal_end - vocal_start) * frac0
            end_t = vocal_start + (vocal_end - vocal_start) * frac1
        else:
            w0 = char_to_word[idx]
            w1 = char_to_word[end_idx - 1]
            start_t = float(words[w0]["start"])
            end_t = float(words[w1]["end"])

        end_t = max(end_t, start_t + 1.0)
        cues.append(LyricCue(start=start_t, end=end_t, text=line))
        pos = max(pos, idx + len(needle))

    return cues


def load_lyrics_via_asr(
    music_file: Path,
    *,
    lyrics_path: Path | None = None,
    duration: float | None = None,
    no_lyrics: bool = False,
    cfg: dict[str, Any] | None = None,
    refresh: bool = False,
) -> tuple[list[LyricCue], dict[str, Any]]:
    """
    Transcribe vocals with faster-whisper for subtitle timing.
    If a .txt/.lrc sidecar exists, align those lines to ASR; else use ASR text.
    """
    meta: dict[str, Any] = {
        "lyrics_enabled": False,
        "lyrics_file": None,
        "lyrics_format": None,
        "lyrics_line_count": 0,
        "lyrics_source": "none",
        "lyrics_asr": False,
        "lyrics_asr_model": None,
        "lyrics_asr_cache": None,
    }
    if no_lyrics or not cfg:
        return [], meta

    if not cfg.get("lyrics_asr_enabled", True):
        return [], meta

    music_file = music_file.expanduser().resolve()
    cache_path = _asr_cache_path(music_file, cfg)
    model_size = str(cfg.get("lyrics_asr_model") or "medium")
    language = cfg.get("lyrics_asr_language")
    if language in ("null", "auto", ""):
        language = None

    segments: list[dict[str, Any]] | None = None
    words: list[dict[str, Any]] | None = None

    cached = None if refresh else _read_cache(cache_path, expected_model=model_size)
    if cached:
        segments = cached.get("segments")
        words = cached.get("words")
        meta["lyrics_asr_cache"] = str(cache_path)
        meta["lyrics_source"] = "asr_cache"

    if not segments:
        res = transcribe_and_cache(music_file, cfg, refresh=refresh)
        cached = _read_cache(cache_path, expected_model=model_size) or {}
        segments = cached.get("segments")
        words = cached.get("words")
        meta["lyrics_asr_cache"] = res.get("cache") or str(cache_path)
        meta["lyrics_source"] = "asr"

    meta["lyrics_asr"] = True
    meta["lyrics_asr_model"] = model_size

    lyric_lines = _read_lyric_lines(lyrics_path, music_file, cfg)
    if lyric_lines and words:
        cues = _align_lines_to_words(lyric_lines, words)
        meta["lyrics_format"] = "asr_aligned"
        if lyrics_path:
            meta["lyrics_file"] = str(lyrics_path)
        else:
            found = find_lyrics_for_music(music_file, cfg=cfg)
            meta["lyrics_file"] = str(found) if found else None
    else:
        cues = _segments_to_cues(segments or [])
        meta["lyrics_format"] = "asr_segments"

    meta.update({
        "lyrics_enabled": bool(cues),
        "lyrics_line_count": len(cues),
    })
    return cues, meta
