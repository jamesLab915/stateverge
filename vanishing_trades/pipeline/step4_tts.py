"""Step 4 —— 文本转语音。

优先 ElevenLabs（需 ELEVENLABS_API_KEY），否则回退到 macOS `say`。
为脚本的每个段落单独配音，记录每段时长，供 step5 对齐字幕与画面。

产物：
  processed/<trade>/tts_<lang>/seg_000.wav ...
  processed/<trade>/tts_<lang>/manifest.json   # 每段文本 + 音频 + 时长
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from config import settings
from pipeline import ffmpeg
from pipeline.cosyvoice_client import configured as cosyvoice_configured, synthesize_to_wav as cosyvoice_synthesize
from pipeline.elevenlabs_client import api_key_configured, synthesize_to_wav
from pipeline.log import get_logger
from pipeline.step3_script import load_script

log = get_logger("step4_tts")


def _tts_dir(trade: str, lang: str) -> Path:
    d = settings.processed_dir_for(trade) / f"tts_{lang}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _synthesize_macos(text: str, lang: str, out_wav: Path) -> None:
    voice = settings.macos_voice_zh if lang == "zh" else settings.macos_voice_en
    with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as tmp:
        aiff_path = Path(tmp.name)
    try:
        subprocess.run(
            ["say", "-v", voice, "-o", str(aiff_path), text],
            check=True,
            capture_output=True,
            text=True,
        )
        ffmpeg.run(["ffmpeg", "-y", "-i", str(aiff_path), "-ar", "44100", "-ac", "1", str(out_wav)])
    finally:
        aiff_path.unlink(missing_ok=True)


def _synthesize(text: str, lang: str, out_wav: Path, *, prefer_elevenlabs: bool = True) -> str:
    """返回实际使用的 engine 名称。"""
    if prefer_elevenlabs and api_key_configured():
        try:
            synthesize_to_wav(text, lang, out_wav)
            return "elevenlabs"
        except Exception as exc:  # noqa: BLE001 - 失败则回退 say
            log.warning("ElevenLabs 失败（%s），回退到 macOS say", exc)
    if prefer_elevenlabs and not api_key_configured():
        log.warning("未配置 ELEVENLABS_API_KEY，使用 macOS say")
    _synthesize_macos(text, lang, out_wav)
    return "macos-say"


def _synthesize_cosyvoice(text: str, out_wav: Path) -> None:
    if not cosyvoice_configured():
        raise RuntimeError(
            "CosyVoice 未安装。运行: vanishing_trades/scripts/setup_cosyvoice.sh"
        )
    cosyvoice_synthesize(text, out_wav)


def run(
    trade: str,
    script_path: str | Path,
    lang: str,
    force: bool = False,
    *,
    tts_engine: str = "auto",
) -> Path:
    """为脚本配音，返回 manifest.json 路径。

    tts_engine: auto | elevenlabs | say | cosyvoice
    """
    prefer_elevenlabs = tts_engine in ("auto", "elevenlabs")
    if tts_engine == "elevenlabs" and not api_key_configured():
        from pipeline.elevenlabs_client import require_api_key  # noqa: PLC0415

        require_api_key()
    if tts_engine == "cosyvoice" and not cosyvoice_configured():
        raise RuntimeError(
            "CosyVoice 未配置。请安装 ~/CosyVoice 并运行 scripts/setup_cosyvoice.sh"
        )

    script = load_script(script_path)
    segments = script["segments"]
    out_dir = _tts_dir(trade, lang)
    manifest_path = out_dir / "manifest.json"

    if manifest_path.exists() and not force:
        log.info("TTS manifest 已存在：%s", manifest_path)
        return manifest_path

    if tts_engine == "cosyvoice":
        engine_label = "cosyvoice"
    elif tts_engine == "say":
        engine_label = "macos-say"
    else:
        engine_label = "elevenlabs" if prefer_elevenlabs and api_key_configured() else "macos-say"
    log.info("用 %s 为 %d 段配音（%s）", engine_label, len(segments), lang)

    entries = []
    used_engine = engine_label
    for i, text in enumerate(segments):
        wav = out_dir / f"seg_{i:03d}.wav"
        if not wav.exists() or force:
            log.info("[%d/%d] 配音中…", i + 1, len(segments))
            if tts_engine == "cosyvoice":
                _synthesize_cosyvoice(text, wav)
                used_engine = "cosyvoice"
            elif tts_engine == "say":
                _synthesize_macos(text, lang, wav)
                used_engine = "macos-say"
            else:
                used_engine = _synthesize(text, lang, wav, prefer_elevenlabs=prefer_elevenlabs)
        duration = ffmpeg.probe_duration(wav)
        entries.append({"index": i, "text": text, "audio": str(wav), "duration": duration})

    manifest = {
        "trade": trade,
        "lang": lang,
        "engine": used_engine,
        "title": script.get("title", trade),
        "segments": entries,
        "total_duration": round(sum(e["duration"] for e in entries), 3),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("配音完成，总时长 %.1f 秒 -> %s", manifest["total_duration"], manifest_path.name)
    return manifest_path
