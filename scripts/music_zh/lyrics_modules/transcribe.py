from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config


from stateverge_music.lyrics_catalog import compact_zh


def _parse_srt(text: str) -> list[tuple[float, float, str]]:
    text = text.lstrip("\ufeff")
    blocks = re.split(r"\n\s*\n", text.strip())
    cues: list[tuple[float, float, str]] = []

    def parse_ts(ts: str) -> float:
        ts = ts.strip().replace(",", ".")
        h, m, s = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        if "-->" not in lines[1]:
            continue
        a, b = [x.strip() for x in lines[1].split("-->", 1)]
        body = "\n".join(lines[2:]).strip()
        if body:
            cues.append((parse_ts(a), parse_ts(b), body))
    return cues


def _write_srt(cues: list[tuple[float, float, str]], path: Path) -> None:
    lines: list[str] = []

    def fmt(t: float) -> str:
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = int(t % 60)
        ms = int(round((t - int(t)) * 1000))
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    for i, (a, b, text) in enumerate(cues, 1):
        text = (text or "").strip()
        if not text:
            continue
        if b <= a:
            b = a + 0.35
        lines.extend([str(i), f"{fmt(a)} --> {fmt(b)}", text, ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def compact_text_from_srt(srt_path: Path) -> str:
    if not srt_path.is_file():
        return ""
    cues = _parse_srt(srt_path.read_text(encoding="utf-8", errors="replace"))
    return compact_zh("".join(text for _a, _b, text in cues))


def catalog_asr_similarity(catalog_lyrics: str, asr_compact: str) -> float:
    import difflib

    from stateverge_music.lyrics_catalog import catalog_to_plain_lines

    cat = compact_zh("".join(catalog_to_plain_lines(catalog_lyrics)))
    asr = compact_zh(asr_compact)
    if not cat or not asr:
        return 0.0
    return float(difflib.SequenceMatcher(None, cat, asr).ratio())


def _clean_asr_text(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    text = text.lstrip("- ").strip()
    return text


def _lang_is_zh(lang: str) -> bool:
    return str(lang or "").lower().startswith("zh")


def _normalize_cue_text(text: str, *, lang: str) -> str:
    text = _clean_asr_text(text)
    if _lang_is_zh(lang):
        return re.sub(r"\s+", "", text)
    return text


def _join_tokens(tokens: list[str], *, lang: str) -> str:
    if not tokens:
        return ""
    if _lang_is_zh(lang):
        return "".join(tokens)
    return " ".join(tokens)


def _wrap_subtitle_text(text: str, *, max_chars: int = 42, lang: str = "en") -> str:
    text = _normalize_cue_text(text, lang=lang)
    if not text:
        return text
    if _lang_is_zh(lang):
        lines: list[str] = []
        i = 0
        while i < len(text) and len(lines) < 2:
            lines.append(text[i : i + max_chars])
            i += max_chars
        return "\n".join(lines)

    words = text.split()
    if not words:
        return text
    lines = []
    cur: list[str] = []
    for w in words:
        trial = (" ".join(cur + [w])).strip()
        if cur and len(trial) > max_chars:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines[:2])


# Real-artist credit names Whisper hallucinates on AI/original Mandopop vocals.
# These are NEVER valid lyric content — scrub anywhere in a cue, any position.
_ZH_CREDIT_ARTIST_RE = re.compile(r"李宗盛|宗盛")
# Pure credit role-words (作詞/作曲/編曲…). Also never lyric content here — scrub anywhere.
_ZH_CREDIT_ROLE_RE = re.compile(r"詞曲|词曲|作詞|作词|作曲|編曲|编曲")


def _strip_zh_credit_hallucination(text: str) -> str:
    """Remove Whisper's recurring 詞曲/作詞/作曲 + 李宗盛 credit hallucination from a cue.

    Handles prefix, suffix, and mid-line placements (Whisper glues the credit
    anywhere — and may split it across cues), so we scrub the artist name and
    credit role-words at ANY position, not just the leading edge.
    """
    t = re.sub(r"\s+", "", (text or "").strip())
    if not t:
        return ""
    # Common Mandopop credit prefixes Whisper hallucinates on AI/original vocals.
    credit_prefix = re.compile(
        r"^(?:"
        r"(?:詞曲|词曲|作詞|作词|作曲|編曲|编曲)"
        r"[作詞曲李宗盛\s·,，\.]*"
        r")+"
    )
    for _ in range(4):
        nxt = credit_prefix.sub("", t)
        nxt = re.sub(r"^(?:李宗盛|宗盛)", "", nxt)
        nxt = re.sub(r"^作曲?李$", "", nxt)
        if nxt == t:
            break
        t = nxt
    # Hard, position-agnostic scrub: the artist credit name + role-words may be
    # glued to the start, end, or middle of an otherwise-valid lyric line.
    t = _ZH_CREDIT_ARTIST_RE.sub("", t)
    t = _ZH_CREDIT_ROLE_RE.sub("", t)
    return t.strip()


def _cue_is_credit_only(text: str) -> bool:
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return True
    if "李宗盛" in compact and len(compact) <= 16:
        return True
    if re.fullmatch(r"(?:詞|词|曲|作|詞|词曲|作詞|作词|作曲|編曲|编曲|李|宗|盛)+", compact):
        return True
    if re.match(r"^(?:詞曲|词曲|作詞|作词).{0,8}(?:作曲|李宗盛)?$", compact):
        return True
    return False


def _filter_zh_credit_hallucinations(
    cues: list[tuple[float, float, str]],
) -> list[tuple[float, float, str]]:
    out: list[tuple[float, float, str]] = []
    for a, b, text in cues:
        cleaned = _strip_zh_credit_hallucination(text)
        if not cleaned or _cue_is_credit_only(cleaned):
            continue
        if cleaned != re.sub(r"\s+", "", text):
            text = cleaned
        else:
            text = cleaned
        out.append((a, b, text))
    return out


def _filter_zh_prompt_hallucinations(
    cues: list[tuple[float, float, str]],
    *,
    lead_seconds: float = 50.0,
) -> list[tuple[float, float, str]]:
    """Drop Whisper echo of ASR initial_prompt boilerplate at song intro."""
    junk_markers = (
        "华语流行",
        "中文歌词",
        "普通话演唱",
        "华语情歌",
        "中文歌",
        "普通话",
        "演唱",
    )
    out: list[tuple[float, float, str]] = []
    for a, b, text in cues:
        compact = re.sub(r"\s+", "", text)
        if not compact:
            continue
        if a < lead_seconds:
            if compact.count("普通话") >= 1 and compact.count("演唱") >= 1 and len(compact) <= 36:
                continue
            if sum(1 for m in junk_markers if m in compact) >= 2 and len(compact) <= 40:
                continue
            junk_only = re.sub(
                r"[华语流行情歌中文词曲普通话演唱，,.《》\s]",
                "",
                compact,
            )
            if not junk_only and len(compact) <= 40:
                continue
        out.append((a, b, text))
    return out or cues


def _segment_words(segment: Any) -> list[tuple[float, float, str]]:
    words: list[tuple[float, float, str]] = []
    raw_words = getattr(segment, "words", None) or []
    for w in raw_words:
        token = _clean_asr_text(str(getattr(w, "word", "") or ""))
        if not token:
            continue
        start = float(getattr(w, "start", 0.0) or 0.0)
        end = float(getattr(w, "end", start) or start)
        if end <= start:
            end = start + 0.12
        words.append((start, end, token))
    if words:
        return words
    text = _clean_asr_text(str(getattr(segment, "text", "") or ""))
    if not text:
        return []
    start = float(getattr(segment, "start", 0.0) or 0.0)
    end = float(getattr(segment, "end", start) or start)
    if end <= start:
        end = start + 0.5
    return [(start, end, text)]


def _cues_from_words(
    word_items: list[tuple[float, float, str]],
    *,
    lang: str,
) -> list[tuple[float, float, str]]:
    """Build subtitle cues from Whisper word timestamps (preserves vocal sync)."""
    cfg = load_config()
    max_words = int(cfg.get("asr_max_words_per_cue") or 7)
    max_chars = int(cfg.get("subtitle_max_chars_per_cue") or 84) // 2
    max_dur = float(cfg.get("lyrics_max_cue_seconds") or 6.5)
    min_dur = float(cfg.get("lyrics_min_cue_seconds") or 1.0)

    cues: list[tuple[float, float, str]] = []
    buf: list[str] = []
    start: float | None = None
    end: float = 0.0

    def flush() -> None:
        nonlocal buf, start, end
        if not buf or start is None:
            buf = []
            start = None
            return
        text = _wrap_subtitle_text(_join_tokens(buf, lang=lang), max_chars=max_chars, lang=lang)
        if text and end > start:
            cues.append((start, max(end, start + min_dur), text))
        buf = []
        start = None

    for w_start, w_end, token in word_items:
        token = _normalize_cue_text(token, lang=lang)
        if not token:
            continue
        if start is None:
            start = w_start
        if _lang_is_zh(lang):
            buf.append(token)
        else:
            buf.append(token)
        end = w_end
        punct = token.endswith((".", "!", "?", ",", "。", "！", "？", "，"))
        dur = end - (start or end)
        if len(buf) >= max_words or dur >= max_dur or punct:
            flush()

    flush()
    return _normalize_cues(cues)


def _normalize_cues(cues: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """Remove overlaps while keeping Whisper word timing as close as possible."""
    if not cues:
        return cues
    cfg = load_config()
    min_dur = float(cfg.get("lyrics_min_cue_seconds") or 1.0)
    gap = 0.04
    out: list[tuple[float, float, str]] = []
    prev_end = 0.0
    for a, b, text in cues:
        a = max(a, prev_end + gap)
        if b <= a:
            b = a + min_dur
        if out and a < out[-1][1]:
            pa, pb, pt = out[-1]
            split = max(pa + min_dur, a - gap)
            if split < pb:
                out[-1] = (pa, split, pt)
        out.append((a, b, text))
        prev_end = b
    return out


def _cues_from_segments(segments: list[Any], *, lang: str) -> list[tuple[float, float, str]]:
    cfg = load_config()
    max_chars = int(cfg.get("subtitle_max_chars_per_cue") or 84) // 2
    use_words = bool(cfg.get("asr_use_word_timestamps", True))

    if use_words:
        words: list[tuple[float, float, str]] = []
        for seg in segments:
            words.extend(_segment_words(seg))
        if words:
            cues = _cues_from_words(words, lang=lang)
            if _lang_is_zh(lang):
                cues = _filter_zh_prompt_hallucinations(cues)
                cues = _filter_zh_credit_hallucinations(cues)
            return cues

    cues: list[tuple[float, float, str]] = []
    for seg in segments:
        text = _normalize_cue_text(str(getattr(seg, "text", "") or ""), lang=lang)
        if not text:
            continue
        a = float(getattr(seg, "start", 0.0) or 0.0)
        b = float(getattr(seg, "end", a) or a)
        if b <= a:
            b = a + 0.35
        cues.append((a, b, _wrap_subtitle_text(text, max_chars=max_chars, lang=lang)))
    cues = _normalize_cues(cues)
    if _lang_is_zh(lang):
        cues = _filter_zh_prompt_hallucinations(cues)
        cues = _filter_zh_credit_hallucinations(cues)
    return cues


def transcribe_to_srt(
    audio_path: Path,
    srt_path: Path,
    *,
    initial_prompt: str = "",
    log: list[str] | None = None,
) -> bool:
    log = log or []
    cfg = load_config()
    lang = str(cfg.get("whisper_language") or "en")
    model_size = str(cfg.get("whisper_model_size") or "medium")

    # 1) faster-whisper (primary) — word timestamps for burn-in sync
    try:
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel(model_size, device="auto", compute_type="auto")
        segments, info = model.transcribe(
            str(audio_path),
            language=lang,
            vad_filter=False,
            beam_size=5,
            best_of=5,
            temperature=0.0,
            condition_on_previous_text=False,
            word_timestamps=True,
            initial_prompt=(initial_prompt or "")[:200] or None,
            no_speech_threshold=0.35,
        )
        seg_list = list(segments)
        cues = _cues_from_segments(seg_list, lang=lang)
        if cues:
            _write_srt(cues, srt_path)
            coverage = cues[-1][1]
            word_n = sum(len(_segment_words(s)) for s in seg_list)
            log.append(
                f"transcribe_backend=faster_whisper model={model_size} "
                f"word_timestamps=1 words={word_n} cues={len(cues)} "
                f"coverage_end={coverage:.1f}s audio={float(info.duration or 0):.1f}s"
            )
            return True
    except Exception as exc:
        log.append(f"faster_whisper_unavailable:{exc!r}")

    # 2) openai-whisper CLI
    cli = shutil.which("whisper")
    if cli:
        work = srt_path.parent / "_whisper_cli"
        work.mkdir(parents=True, exist_ok=True)
        cmd = [
            cli,
            str(audio_path),
            "--language",
            lang,
            "--model",
            model_size,
            "--output_dir",
            str(work),
            "--output_format",
            "srt",
            "--beam_size",
            "5",
            "--best_of",
            "5",
            "--temperature",
            "0",
            "--word_timestamps",
            "True",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        except subprocess.SubprocessError as exc:
            log.append(f"whisper_cli_failed:{exc!r}")
            r = None
        produced = work / f"{audio_path.stem}.srt"
        if r and r.returncode == 0 and produced.is_file():
            srt_path.write_text(produced.read_text(encoding="utf-8"), encoding="utf-8")
            log.append("transcribe_backend=openai_whisper_cli")
            return True

    log.append("transcribe_failed_no_backend")
    return False
