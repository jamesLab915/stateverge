"""Local Qwen3-TTS inference (Apple Silicon / MPS friendly, no flash-attn).

Usage:
    scripts/tts_qwen/.venv/bin/python scripts/tts_qwen/generate_qwen_tts.py \\
        --text-file topics/<slug>/brief/narration_script.txt \\
        --speaker Uncle_Fu --language Chinese \\
        --out topics/<slug>/audio/voice_qwen.wav
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--speaker", default="Uncle_Fu")
    ap.add_argument("--language", default="Chinese")
    ap.add_argument("--instruct", default="")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--dtype", default="float16", choices=["float16", "float32", "bfloat16"])
    ns = ap.parse_args()

    text = ns.text_file.read_text(encoding="utf-8").strip()
    # drop a leading《标题》line if present, keep it out of narration audio
    lines = [l for l in text.splitlines() if l.strip()]
    if lines and lines[0].strip().startswith("《"):
        lines = lines[1:]
    text = "\n".join(lines).strip()

    dtype = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[ns.dtype]

    print(f"[qwen_tts] loading {ns.model} on {ns.device} ({ns.dtype}) ...", flush=True)
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(ns.model, device_map=ns.device, dtype=dtype)
    print(f"[qwen_tts] loaded in {time.time() - t0:.1f}s", flush=True)

    print(f"[qwen_tts] speakers available: {model.get_supported_speakers()}", flush=True)
    print(f"[qwen_tts] generating ({len(text)} chars) with speaker={ns.speaker} ...", flush=True)
    t0 = time.time()
    wavs, sr = model.generate_custom_voice(
        text=text,
        language=ns.language,
        speaker=ns.speaker,
        instruct=ns.instruct or None,
    )
    print(f"[qwen_tts] generated in {time.time() - t0:.1f}s, sr={sr}", flush=True)

    ns.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(ns.out), wavs[0], sr)
    print(f"[qwen_tts] wrote {ns.out}", flush=True)


if __name__ == "__main__":
    main()
