"""旁白生成：优先 ElevenLabs；失败（如免费档 402 / 网络错误）时回退 macOS say。"""
import os
import shutil
import subprocess

import requests

from config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_VOICE_ID,
    FFMPEG_PATH,
    SAY_RATE,
    SAY_VOICE,
    TTS_FALLBACK_SAY,
)


def _via_elevenlabs(plain_text: str, cache_path: str) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}"
    headers = {"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"}
    payload = {
        "text": plain_text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.3,
            "use_speaker_boost": True,
        },
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=120)
    resp.raise_for_status()
    with open(cache_path, "wb") as f:
        f.write(resp.content)


def _via_say(plain_text: str, cache_path: str) -> None:
    if not shutil.which("say"):
        raise RuntimeError("macOS say 不可用")
    aiff = cache_path.replace(".mp3", ".aiff")
    txt = cache_path.replace(".mp3", ".txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write(plain_text)
    subprocess.run(["say", "-v", SAY_VOICE, "-r", str(SAY_RATE), "-f", txt, "-o", aiff], check=True)
    subprocess.run(
        [FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error", "-i", aiff,
         "-codec:a", "libmp3lame", "-q:a", "2", cache_path],
        check=True,
    )


def generate_audio(plain_text: str, artwork_cn: str) -> str:
    os.makedirs("./cache/audio", exist_ok=True)
    cache_path = f"./cache/audio/{artwork_cn}.mp3"
    if os.path.exists(cache_path):
        print("  ✓ 使用缓存音频")
        return cache_path

    if ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID:
        try:
            _via_elevenlabs(plain_text, cache_path)
            print(f"  ✓ 音频生成完成（ElevenLabs）：{cache_path}")
            return cache_path
        except Exception as e:
            if not TTS_FALLBACK_SAY:
                raise
            print(f"  ⚠ ElevenLabs 失败（{e}），回退 macOS say")

    _via_say(plain_text, cache_path)
    print(f"  ✓ 音频生成完成（say 回退）：{cache_path}")
    return cache_path
