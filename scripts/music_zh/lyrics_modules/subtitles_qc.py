from __future__ import annotations

import re
from pathlib import Path

from stateverge_music.config import load_config
from stateverge_music.transcribe import _parse_srt


def qc_lyrics_srt(
    srt_path: Path,
    *,
    audio_duration: float,
    lang: str | None = None,
) -> tuple[bool, list[str]]:
    cfg = load_config()
    lang = lang or str(cfg.get("whisper_language") or "zh")
    issues: list[str] = []
    cues = _parse_srt(srt_path.read_text(encoding="utf-8", errors="replace")) if srt_path.is_file() else []
    if len(cues) < int(cfg.get("lyrics_qc_min_cues") or 8):
        issues.append(f"too_few_cues:{len(cues)}")

    junk = (
        "普通话演唱",
        "华语流行情歌",
        "中文歌词",
        "华语情歌",
        "李宗盛",
        "詞曲",
        "词曲",
        "作詞",
        "作词",
    )
    # Real-artist credit names must NEVER appear at any timestamp (not just the
    # lead) — a single hit fails QC so the contaminated MV cannot publish.
    banned_anywhere = ("李宗盛", "宗盛")
    lead = float(cfg.get("lyrics_qc_junk_lead_seconds") or 50.0)
    for a, _b, text in cues:
        compact = re.sub(r"\s+", "", text)
        if any(b in compact for b in banned_anywhere):
            issues.append(f"banned_artist_name:{compact[:24]}")
            break
        if lang.startswith("zh") and re.search(r"[\u4e00-\u9fff] [\u4e00-\u9fff]", text):
            issues.append("spaced_cjk_chars")
            break
        if a < lead and any(j in compact for j in junk):
            issues.append(f"junk_phrase_in_lead:{compact[:24]}")
            break

    if cues and audio_duration > 30:
        coverage = cues[-1][1] / audio_duration
        min_cov = float(cfg.get("lyrics_qc_min_coverage_ratio") or 0.55)
        if coverage < min_cov:
            issues.append(f"low_coverage:{coverage:.2f}")

    return (len(issues) == 0, issues)
