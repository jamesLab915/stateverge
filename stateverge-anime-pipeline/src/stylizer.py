"""Stylize extracted frames with ComfyUI (Flux Schnell + dual ControlNet).

The ComfyUI graph is loaded from a workflow JSON (API format) and patched per
frame. Patching is done by matching each node's `_meta.title` against the
`comfy.inject` title map in config.yaml, so you can replace the bundled
workflow with one you exported from ComfyUI without touching this code — just
keep the node titles consistent.

A single fixed seed is reused across all frames of a video to maximize
temporal consistency of the anime conversion.

Resume: frames already present in the stylized dir are skipped.
"""

from __future__ import annotations

import copy
import glob
import json
import os
import time

from .comfy_client import ComfyClient, ComfyError
from .logger import get_logger, track

_LOG = get_logger()
FRAME_GLOB = "frame_*.png"


class StylizeError(RuntimeError):
    pass


def load_workflow(path: str) -> dict:
    if not os.path.isfile(path):
        raise StylizeError(
            f"Workflow not found: {path}. Export a Flux+ControlNet workflow "
            "from ComfyUI (Save API Format) and point comfy.workflow at it."
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _node_by_title(graph: dict, title: str) -> dict | None:
    for node in graph.values():
        if (node.get("_meta") or {}).get("title") == title:
            return node
    return None


def _set_input(graph: dict, title: str, key: str, value) -> None:
    """Set inputs[key]=value on the node with the given title, if present."""
    node = _node_by_title(graph, title)
    if node is not None and "inputs" in node:
        node["inputs"][key] = value


def _set_first_existing(graph: dict, title: str, candidates: dict) -> None:
    """Set whichever of `candidates` keys already exist on the node."""
    node = _node_by_title(graph, title)
    if node is None or "inputs" not in node:
        return
    for key, value in candidates.items():
        if key in node["inputs"]:
            node["inputs"][key] = value


def build_static_graph(cfg) -> dict:
    """Load the workflow and apply all per-video (non-frame) settings once."""
    graph = load_workflow(cfg.workflow_path)
    inj = cfg.get("comfy.inject", {})
    models = cfg.get("comfy.models", {})
    sampler = cfg.get("comfy.sampler", {})
    cn = cfg.get("comfy.controlnet", {})

    # Prompts.
    _set_input(graph, inj.get("positive", "POSITIVE"), "text", cfg.get("prompt.positive"))
    _set_input(graph, inj.get("negative", "NEGATIVE"), "text", cfg.get("prompt.negative"))

    # Models (only keys that exist on each loader are touched).
    _set_first_existing(graph, inj.get("unet", "UNET_LOADER"),
                        {"unet_name": models.get("unet")})
    _set_first_existing(graph, inj.get("dual_clip", "DUAL_CLIP"),
                        {"clip_name1": models.get("clip_l"),
                         "clip_name2": models.get("t5")})
    _set_first_existing(graph, inj.get("vae", "VAE_LOADER"),
                        {"vae_name": models.get("vae")})
    _set_first_existing(graph, inj.get("controlnet_depth", "CN_DEPTH_LOADER"),
                        {"control_net_name": models.get("controlnet_depth")})
    _set_first_existing(graph, inj.get("controlnet_lineart", "CN_LINEART_LOADER"),
                        {"control_net_name": models.get("controlnet_lineart")})

    # ControlNet strengths (preserve geometry / edges).
    _set_input(graph, inj.get("controlnet_depth_apply", "CN_DEPTH_APPLY"),
               "strength", cn.get("depth_strength"))
    _set_input(graph, inj.get("controlnet_lineart_apply", "CN_LINEART_APPLY"),
               "strength", cn.get("lineart_strength"))

    # Sampler / guidance.
    _set_input(graph, inj.get("flux_guidance", "FLUX_GUIDANCE"),
               "guidance", sampler.get("guidance"))
    _set_first_existing(graph, inj.get("scheduler", "SCHEDULER"),
                        {"steps": sampler.get("steps"),
                         "denoise": sampler.get("denoise")})

    # Fixed seed across frames for temporal consistency.
    _set_first_existing(graph, inj.get("seed", "NOISE"),
                        {"noise_seed": sampler.get("seed"),
                         "seed": sampler.get("seed")})
    return graph


def _color_correct(path: str, saturation: float, contrast: float) -> None:
    from PIL import Image, ImageEnhance
    img = Image.open(path)
    if saturation and saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    if contrast and contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    img.save(path)


def stylize(cfg, frames_dir: str, stylized_dir: str, force: bool = False,
            dry_run: bool = False, failed_log: str | None = None) -> tuple[int, int]:
    """Stylize every frame in `frames_dir`. Returns (ok_count, fail_count)."""
    if dry_run:
        frames = sorted(glob.glob(os.path.join(frames_dir, FRAME_GLOB)))
        _LOG.info("[dry-run] would stylize %d frame(s) via ComfyUI (%s) -> %s",
                  len(frames), cfg.get("comfy.url"), stylized_dir)
        return len(frames), 0

    client = ComfyClient(
        url=cfg.get("comfy.url"),
        timeout=cfg.get("comfy.timeout_seconds", 1200),
        poll_interval=cfg.get("comfy.poll_interval", 1.0),
    )
    if not client.reachable():
        raise StylizeError(
            f"ComfyUI not reachable at {cfg.get('comfy.url')}. "
            "Start it: cd ~/ComfyUI && python3 main.py --force-fp16"
        )

    os.makedirs(stylized_dir, exist_ok=True)
    if force:
        for f in glob.glob(os.path.join(stylized_dir, FRAME_GLOB)):
            os.remove(f)

    frames = sorted(glob.glob(os.path.join(frames_dir, FRAME_GLOB)))
    if not frames:
        raise StylizeError(f"No frames in {frames_dir}; run extraction first.")

    inj = cfg.get("comfy.inject", {})
    image_title = inj.get("input_image", "INPUT_IMAGE")
    do_color = bool(cfg.get("prompt.color_correction"))
    sat = cfg.get("prompt.saturation", 1.0)
    con = cfg.get("prompt.contrast", 1.0)
    delay = cfg.get("comfy.frame_delay_seconds", 0.0)

    static = build_static_graph(cfg)
    ok = fail = 0
    total = len(frames)

    for frame in track(frames, desc="stylize", total=total):
        name = os.path.basename(frame)
        dest = os.path.join(stylized_dir, name)
        if os.path.exists(dest):
            ok += 1
            continue
        try:
            uploaded = client.upload_image(frame)
            graph = copy.deepcopy(static)
            _set_input(graph, image_title, "image", uploaded)
            pid = client.queue_prompt(graph)
            entry = client.wait(pid)
            client.download_first_image(entry, dest)
            if do_color:
                _color_correct(dest, sat, con)
            ok += 1
        except Exception as exc:  # noqa: BLE001 - keep going on per-frame errors
            fail += 1
            _LOG.error("stylize %s FAILED: %s", name, exc)
            if failed_log:
                with open(failed_log, "a", encoding="utf-8") as fh:
                    fh.write(f"{name}\t{exc}\n")
        if delay:
            time.sleep(delay)

    _LOG.info("stylize complete: %d ok / %d failed", ok, fail)
    return ok, fail
