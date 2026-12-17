"""Whisper / faster-whisper subtitle generation → .srt."""

from __future__ import annotations

from pathlib import Path

from agents.common import get_config, get_logger, log_error, resolve_path, safe_stem


def srt_path(path: Path) -> Path:
    cache = resolve_path("cache_dir") / safe_stem(path)
    cache.mkdir(parents=True, exist_ok=True)
    return cache / f"{safe_stem(path)}.srt"


def _format_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def segments_to_srt(segments: list) -> str:
    lines: list[str] = []
    for i, seg in enumerate(segments, 1):
        start = _format_ts(seg.start)
        end = _format_ts(seg.end)
        text = (seg.text or "").strip()
        lines.append(f"{i}")
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def generate_subtitles(path: Path) -> Path | None:
    """Transcribe with faster-whisper and write .srt."""
    log = get_logger("video-agent.subtitle")
    out = srt_path(path)
    cfg = get_config()
    sub = cfg.get("subtitle") or {}
    model_size = sub.get("model_size") or "small"
    language = sub.get("language")
    device = sub.get("device") or "auto"
    compute_type = sub.get("compute_type") or "auto"

    try:
        from faster_whisper import WhisperModel

        if device == "auto":
            device = "cpu"
        if compute_type == "auto":
            compute_type = "int8"

        log.info("loading whisper model '%s' on %s", model_size, device)
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
        segments, info = model.transcribe(
            str(path),
            language=language,
            vad_filter=True,
        )
        seg_list = list(segments)
        srt_text = segments_to_srt(seg_list)
        out.write_text(srt_text, encoding="utf-8")
        log.info(
            "subtitles: %s → %s (%d segments, lang=%s)",
            path.name,
            out.name,
            len(seg_list),
            getattr(info, "language", "?"),
        )
        return out
    except ImportError:
        log.warning("faster-whisper not installed; skipping subtitles for %s", path.name)
        return None
    except Exception as exc:
        log_error(f"subtitle.generate_subtitles({path})", exc)
        return None
