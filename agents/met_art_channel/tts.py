"""Narration synthesis.

Providers:
  * elevenlabs — reuses scripts/generate_eleven_tts_for_topic.py helpers (paid voices).
  * say        — macOS built-in `say` (free, offline) Chinese TTS fallback.

`tts_provider`: "auto" (elevenlabs then say), "elevenlabs", or "say".
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .config import REPO_ROOT

_ELEVEN_SCRIPT = REPO_ROOT / "scripts" / "generate_eleven_tts_for_topic.py"


def _load_eleven_module():
    if not _ELEVEN_SCRIPT.is_file():
        raise FileNotFoundError(f"missing {_ELEVEN_SCRIPT}")
    spec = importlib.util.spec_from_file_location("_sv_eleven_tts", _ELEVEN_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {_ELEVEN_SCRIPT}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ffprobe_duration(path: Path) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def _say_pick_voice(preferred: str) -> str | None:
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return preferred or None
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if not parts:
            continue
        name = parts[0]
        rows.append((name, line))
    names = {n for n, _ in rows}
    if preferred and preferred in names:
        return preferred
    for name, line in rows:  # first Chinese-locale voice
        if "zh_" in line or "Chinese" in line:
            return name
    return preferred or None


def synthesize_say(narration: str, audio_dir: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    if not shutil.which("say"):
        return {"ok": False, "error": "macOS `say` not available"}
    voice = _say_pick_voice(str(cfg.get("say_voice") or "Tingting"))
    if not voice:
        return {"ok": False, "error": "no Chinese `say` voice found"}

    audio_dir.mkdir(parents=True, exist_ok=True)
    txt = audio_dir / "_say_input.txt"
    aiff = audio_dir / "voice.aiff"
    voice_mp3 = audio_dir / "voice.mp3"
    voice_wav = audio_dir / "voice.wav"
    txt.write_text(narration, encoding="utf-8")

    say_cmd = ["say", "-v", voice, "-r", str(int(cfg.get("say_rate", 180))), "-f", str(txt), "-o", str(aiff)]
    proc = subprocess.run(say_cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not aiff.is_file():
        return {"ok": False, "error": f"say failed: {(proc.stderr or '')[:300]}"}

    for cmd in (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(aiff), "-ar", "48000", "-ac", "2", str(voice_wav)],
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(aiff), "-codec:a", "libmp3lame", "-q:a", "2", str(voice_mp3)],
    ):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            return {"ok": False, "error": f"ffmpeg convert failed: {(r.stderr or '')[:300]}"}

    return {
        "ok": True,
        "provider": "say",
        "voice": voice,
        "voice_mp3": str(voice_mp3),
        "voice_wav": str(voice_wav),
        "duration_sec": _ffprobe_duration(voice_wav),
        "chunks": 1,
    }


def synthesize(narration: str, audio_dir: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    """Dispatch to the configured provider. Returns a status dict."""
    provider = str(cfg.get("tts_provider") or "auto").lower()
    if provider == "say":
        return synthesize_say(narration, audio_dir, cfg)
    result = synthesize_elevenlabs(narration, audio_dir, cfg)
    if result.get("ok") or provider == "elevenlabs":
        return result
    # auto: fall back to macOS say
    fallback = synthesize_say(narration, audio_dir, cfg)
    if fallback.get("ok"):
        fallback["elevenlabs_error"] = result.get("error")
    return fallback


def synthesize_elevenlabs(narration: str, audio_dir: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    """Render narration -> audio_dir/voice.mp3 + voice.wav. Returns a status dict."""
    api_key = (os.environ.get("ELEVENLABS_API_KEY") or "").strip()
    voice_id = (os.environ.get("ELEVENLABS_VOICE_ID") or "").strip()
    if not api_key:
        return {"ok": False, "error": "ELEVENLABS_API_KEY missing in .env"}
    if not voice_id:
        return {"ok": False, "error": "ELEVENLABS_VOICE_ID missing in .env"}
    if not narration.strip():
        return {"ok": False, "error": "empty narration"}

    eleven = _load_eleven_module()
    model_id = (os.environ.get("ELEVENLABS_MODEL_ID") or "").strip() or eleven.DEFAULT_MODEL_ID
    voice_settings = eleven.voice_settings_from_env()

    audio_dir.mkdir(parents=True, exist_ok=True)
    chunks_dir = audio_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    voice_mp3 = audio_dir / "voice.mp3"
    voice_wav = audio_dir / "voice.wav"

    for old in chunks_dir.glob("chunk_*.mp3"):
        try:
            old.unlink()
        except OSError:
            pass

    chunks = eleven.chunk_text(narration, max_chars=int(cfg.get("tts_max_chars", 2500)))
    chunk_paths: list[Path] = []
    for i, c in enumerate(chunks, start=1):
        out = chunks_dir / f"chunk_{i:03d}.mp3"
        try:
            eleven.request_chunk_mp3(
                c,
                api_key=api_key,
                voice_id=voice_id,
                model_id=model_id,
                voice_settings=voice_settings,
                out_path=out,
            )
        except RuntimeError as exc:
            return {"ok": False, "error": f"chunk {i}/{len(chunks)} failed: {exc}"}
        chunk_paths.append(out)
        time.sleep(0.2)

    try:
        eleven.ffmpeg_concat_mp3(chunk_paths, voice_mp3)
        eleven.ffmpeg_mp3_to_wav(voice_mp3, voice_wav)
        info = eleven.ffprobe_info(voice_wav)
    except (RuntimeError, ValueError) as exc:
        return {"ok": False, "error": f"ffmpeg/ffprobe: {exc}"}

    return {
        "ok": True,
        "provider": "elevenlabs",
        "voice_mp3": str(voice_mp3),
        "voice_wav": str(voice_wav),
        "duration_sec": float(info.get("duration_sec") or 0.0),
        "chunks": len(chunk_paths),
        "model_id": model_id,
    }
