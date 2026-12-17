"""CosyVoice 2 本地 TTS 客户端（子进程调用 ~/CosyVoice/cosyvoice_tts.py）。"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

DEFAULT_COSYVOICE_ROOT = Path.home() / "CosyVoice"
DEFAULT_PYTHON = DEFAULT_COSYVOICE_ROOT / ".venv" / "bin" / "python"


def _root() -> Path:
    return Path(os.environ.get("COSYVOICE_ROOT", DEFAULT_COSYVOICE_ROOT)).expanduser()


def _python() -> Path:
    explicit = os.environ.get("COSYVOICE_PYTHON")
    if explicit:
        return Path(explicit).expanduser()
    venv_py = _root() / ".venv" / "bin" / "python"
    if venv_py.is_file():
        return venv_py
    return Path(os.environ.get("PYTHON", "python3"))


def _cli_script() -> Path:
    return _root() / "cosyvoice_tts.py"


def configured() -> bool:
    return _cli_script().is_file()


def synthesize_to_wav(text: str, out_wav: Path, *, speed: float = 1.0, speaker: str | None = None) -> None:
    cli = _cli_script()
    if not cli.is_file():
        raise RuntimeError(
            f"找不到 CosyVoice CLI: {cli}\n"
            "请安装 CosyVoice 并设置 COSYVOICE_ROOT 或 COSYVOICE_PYTHON"
        )
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    spk = speaker or os.environ.get("COSYVOICE_SPEAKER", "mysef")
    cmd = [
        str(_python()),
        str(cli),
        "single",
        text,
        "--output",
        str(out_wav),
        "--speed",
        str(speed),
        "--speaker",
        spk,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"CosyVoice 合成失败: {msg}")
    if not out_wav.is_file() or out_wav.stat().st_size < 512:
        raise RuntimeError("CosyVoice 未生成有效 wav 文件")
