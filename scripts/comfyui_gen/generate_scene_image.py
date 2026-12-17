"""Generate a still image via a local ComfyUI server (SDXL) using its HTTP API.

Requires ComfyUI running locally (default http://127.0.0.1:8188) with
sd_xl_base_1.0.safetensors in models/checkpoints/.

Usage:
    python3 scripts/comfyui_gen/generate_scene_image.py \\
        --prompt "ancient chinese battlefield, ink painting style, dramatic" \\
        --out topics/<slug>/assets/generated/scene_01.png
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
import urllib.request
import uuid
from pathlib import Path

COMFY_URL = "http://127.0.0.1:8188"
COMFYUI_OUTPUT_DIR = Path.home() / "ComfyUI" / "output"
CHECKPOINT = "sd_xl_base_1.0.safetensors"

DEFAULT_NEGATIVE = (
    "modern clothing, cars, phones, text, watermark, low quality, blurry, "
    "deformed, extra limbs, cartoon, anime"
)


def build_workflow(prompt: str, negative: str, width: int, height: int, seed: int, steps: int, cfg: float) -> dict:
    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "dpmpp_2m",
                "scheduler": "karras",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CHECKPOINT}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "sv_scene", "images": ["8", 0]}},
    }


def submit(workflow: dict, client_id: str) -> str:
    payload = json.dumps({"prompt": workflow, "client_id": client_id}).encode("utf-8")
    req = urllib.request.Request(f"{COMFY_URL}/prompt", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    return data["prompt_id"]


def wait_and_fetch(prompt_id: str, timeout: int = 600) -> str:
    t0 = time.time()
    while time.time() - t0 < timeout:
        with urllib.request.urlopen(f"{COMFY_URL}/history/{prompt_id}", timeout=30) as resp:
            hist = json.loads(resp.read().decode())
        if prompt_id in hist:
            outputs = hist[prompt_id]["outputs"]
            for node_out in outputs.values():
                for img in node_out.get("images", []):
                    return img["filename"]
        time.sleep(2)
    raise TimeoutError(f"ComfyUI generation timed out after {timeout}s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--negative", default=DEFAULT_NEGATIVE)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--width", type=int, default=1344)
    ap.add_argument("--height", type=int, default=768)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--steps", type=int, default=28)
    ap.add_argument("--cfg", type=float, default=7.0)
    ns = ap.parse_args()

    seed = ns.seed or int(time.time() * 1000) % (2**31)
    client_id = str(uuid.uuid4())

    workflow = build_workflow(ns.prompt, ns.negative, ns.width, ns.height, seed, ns.steps, ns.cfg)
    print(f"[comfyui_gen] submitting prompt (seed={seed}) ...", flush=True)
    prompt_id = submit(workflow, client_id)
    print(f"[comfyui_gen] prompt_id={prompt_id}, waiting for result ...", flush=True)
    filename = wait_and_fetch(prompt_id)

    src = COMFYUI_OUTPUT_DIR / filename
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, ns.out)
    print(f"[comfyui_gen] wrote {ns.out}", flush=True)


if __name__ == "__main__":
    main()
