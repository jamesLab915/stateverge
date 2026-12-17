"""Local Qwen3-TTS zero-shot voice clone (Apple Silicon / MPS friendly, no flash-attn).

Usage:
    scripts/tts_qwen/.venv/bin/python scripts/tts_qwen/generate_qwen_tts_clone.py \\
        --text-file scripts/tts_qwen/sample_sanguo.txt \\
        --ref-audio scripts/tts_qwen/ref/clone_ref.wav \\
        --ref-text "我们每天这么忙，到底是为了什么，早上睁开眼睛" \\
        --out scripts/tts_qwen/out/sanguo_cloned.wav
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", required=True, type=Path)
    ap.add_argument("--ref-audio", required=True, type=Path)
    ap.add_argument("--ref-text", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--language", default="Chinese")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--dtype", default="float16", choices=["float16", "float32", "bfloat16"])
    ns = ap.parse_args()

    text = ns.text_file.read_text(encoding="utf-8").strip()
    lines = [l for l in text.splitlines() if l.strip()]
    if lines and lines[0].strip().startswith("《"):
        lines = lines[1:]
    text = "\n".join(lines).strip()

    dtype = {"float16": torch.float16, "float32": torch.float32, "bfloat16": torch.bfloat16}[ns.dtype]

    print(f"[qwen_clone] loading {ns.model} on {ns.device} ({ns.dtype}) ...", flush=True)
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(ns.model, device_map=ns.device, dtype=dtype)
    print(f"[qwen_clone] loaded in {time.time() - t0:.1f}s", flush=True)

    print(f"[qwen_clone] cloning from {ns.ref_audio} ({len(text)} chars target text) ...", flush=True)
    t0 = time.time()
    wavs, sr = model.generate_voice_clone(
        text=text,
        language=ns.language,
        ref_audio=str(ns.ref_audio),
        ref_text=ns.ref_text,
    )
    print(f"[qwen_clone] generated in {time.time() - t0:.1f}s, sr={sr}", flush=True)

    ns.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(ns.out), wavs[0], sr)
    print(f"[qwen_clone] wrote {ns.out}", flush=True)


if __name__ == "__main__":
    main()
