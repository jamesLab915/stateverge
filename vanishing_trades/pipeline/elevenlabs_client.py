"""ElevenLabs TTS API 封装。"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from config import settings
from pipeline import ffmpeg
from pipeline.log import get_logger

log = get_logger("elevenlabs")

API_BASE = "https://api.elevenlabs.io/v1"


def api_key_configured() -> bool:
    return bool(settings.elevenlabs_api_key)


def require_api_key() -> str:
    key = settings.elevenlabs_api_key
    if not key:
        raise RuntimeError(
            "未设置 ElevenLabs API Key。请在 .env 或环境变量中配置：\n"
            "  ELEVENLABS_API_KEY=your_key_here"
        )
    return key


def voice_id_for_lang(lang: str) -> str:
    return settings.elevenlabs_voice_zh if lang == "zh" else settings.elevenlabs_voice_en


def list_voices() -> list[dict[str, Any]]:
    import requests  # noqa: PLC0415

    resp = requests.get(
        f"{API_BASE}/voices",
        headers={"xi-api-key": require_api_key()},
        timeout=30,
    )
    resp.raise_for_status()
    return list(resp.json().get("voices") or [])


def format_voices_table(voices: list[dict[str, Any]]) -> str:
    if not voices:
        return "（无可用 voice）"
    header = f"{'VOICE_ID':<26} {'NAME':<22} LABELS"
    lines = [header, "-" * len(header)]
    for v in voices:
        vid = (v.get("voice_id") or "")[:26]
        name = (v.get("name") or "")[:22]
        labels = v.get("labels") or {}
        label_bits = []
        if labels.get("language"):
            label_bits.append(str(labels["language"]))
        if labels.get("accent"):
            label_bits.append(str(labels["accent"]))
        lines.append(f"{vid:<26} {name:<22} {', '.join(label_bits)}")
    return "\n".join(lines)


def synthesize_to_wav(text: str, lang: str, out_wav: Path) -> None:
    """调用 ElevenLabs TTS，输出 44.1kHz mono wav。"""
    import requests  # noqa: PLC0415

    voice = voice_id_for_lang(lang)
    url = f"{API_BASE}/text-to-speech/{voice}"
    headers = {
        "xi-api-key": require_api_key(),
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": settings.elevenlabs_model,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    log.debug("ElevenLabs TTS voice=%s model=%s chars=%d", voice, settings.elevenlabs_model, len(text))
    resp = requests.post(url, headers=headers, json=payload, timeout=120)
    if resp.status_code >= 400:
        detail = resp.text[:300]
        raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {detail}")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp.write(resp.content)
        mp3_path = Path(tmp.name)
    try:
        ffmpeg.run(["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(out_wav)])
    finally:
        mp3_path.unlink(missing_ok=True)
