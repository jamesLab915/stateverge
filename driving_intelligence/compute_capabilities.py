"""Detect Apple Silicon vs NVIDIA so heavy models stay optional."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from typing import Any


def _sysctl(key: str) -> str:
    try:
        r = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, timeout=5)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def detect() -> dict[str, Any]:
    machine = platform.machine().lower()
    system = platform.system()
    apple = system == "Darwin" and machine in ("arm64", "aarch64")
    nvidia = False
    cuda = False
    vram_mb = None
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8,
        )
        if r.returncode == 0 and (r.stdout or "").strip():
            nvidia = True
            cuda = True
            nums = []
            for line in r.stdout.splitlines():
                try:
                    nums.append(float(line.strip()))
                except ValueError:
                    pass
            if nums:
                vram_mb = int(max(nums))
    except Exception:
        pass

    ram_gb = None
    mem = _sysctl("hw.memsize")
    if mem.isdigit():
        ram_gb = round(int(mem) / (1024 ** 3), 1)

    allow_heavy = bool(nvidia and (vram_mb or 0) >= 16000)
    return {
        "APPLE_SILICON": apple,
        "NVIDIA_GPU": nvidia,
        "CUDA": cuda,
        "VRAM_MB": vram_mb,
        "RAM_GB": ram_gb,
        "machine": machine,
        "system": system,
        "ffmpeg": shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg",
        "ffprobe": shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe",
        "tesseract": shutil.which("tesseract"),
        "allow_heavy_vlm": allow_heavy,
        "allow_lfg": allow_heavy,
        "allow_large_batch": allow_heavy,
        "reason": (
            "NVIDIA GPU with >=16GB VRAM"
            if allow_heavy
            else "no NVIDIA / insufficient VRAM — M1-safe backends only"
        ),
        "cpu_count": os.cpu_count() or 4,
    }
