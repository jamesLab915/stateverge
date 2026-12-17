"""Step 2: stylize each extracted frame via the ComfyUI REST API.

For every frame in cfg["FRAMES_DIR"]:
    1. Upload the frame to ComfyUI (/upload/image).
    2. Inject the profile's model / prompts / sampler / denoise into a copy of
       workflow.json.
    3. Submit the prompt (/prompt) and poll /history until it finishes.
    4. Download the result into cfg["STYLIZED_DIR"] with the same frame name.

Design notes (unchanged from the single-profile version):
    - Batch size 1, with a configurable delay between frames, to keep MPS
      memory pressure low on Apple Silicon.
    - Resume: any frame already present in STYLIZED_DIR is skipped.
    - force=True clears cached stylized frames first.
    - Failures are logged to failed_frames.txt and do not stop the run.

All settings are read from the `cfg` dict (built by config.load_profile()).
"""

from __future__ import annotations

import glob
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


class ComfyUIError(RuntimeError):
    pass


def _url(cfg: dict, path: str) -> str:
    return cfg["COMFYUI_URL"].rstrip("/") + path


def check_comfyui(cfg: dict) -> bool:
    """Return True if the ComfyUI server responds."""
    try:
        with urllib.request.urlopen(_url(cfg, "/system_stats"), timeout=5) as resp:
            return resp.status == 200
    except Exception:
        return False


def _require_comfyui(cfg: dict) -> None:
    if not check_comfyui(cfg):
        raise ComfyUIError(
            f"ComfyUI is not reachable at {cfg['COMFYUI_URL']}.\n"
            f"Start it with:\n    {cfg['COMFYUI_START_CMD']}"
        )


def _load_workflow_template(cfg: dict) -> dict:
    with open(cfg["WORKFLOW_JSON"], "r", encoding="utf-8") as fh:
        return json.load(fh)


def _find_node(workflow: dict, class_type: str) -> str | None:
    for node_id, node in workflow.items():
        if node.get("class_type") == class_type:
            return node_id
    return None


def _node_exists(cfg: dict, node_class: str) -> bool:
    """Return True if ComfyUI has the given node class registered.

    Queries /object_info/<class>, which returns a dict keyed by the class name
    when it exists and an empty dict (or 404) when it does not.
    """
    try:
        with urllib.request.urlopen(
            _url(cfg, f"/object_info/{node_class}"), timeout=15
        ) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return False
        raise
    except Exception:
        # Be conservative: if we can't tell, assume it exists and let the
        # normal /prompt validation surface any real problem.
        return True
    return bool(data) and node_class in data


def _swap_to_canny(cfg: dict, workflow: dict) -> None:
    """Replace LineArtPreprocessor with CannyEdgePreprocessor, in place.

    The node id is preserved so downstream links (ControlNetApply -> output)
    keep working.
    """
    nid = _find_node(workflow, "LineArtPreprocessor")
    if nid is None:
        return
    node = workflow[nid]
    image_link = node.get("inputs", {}).get("image")
    node["class_type"] = "CannyEdgePreprocessor"
    node["inputs"] = {
        "image": image_link,
        "low_threshold": cfg["CANNY_LOW_THRESHOLD"],
        "high_threshold": cfg["CANNY_HIGH_THRESHOLD"],
        "resolution": cfg["PREPROCESSOR_RESOLUTION"],
    }
    node["_meta"] = {"title": "Canny Edge Preprocessor (fallback)"}


def ensure_preprocessor(cfg: dict, workflow: dict) -> str:
    """One-time check: keep LineArt if present, else swap to Canny.

    Mutates `workflow` in place and returns the preprocessor class in use.
    Call this once at startup, never per frame.
    """
    if _node_exists(cfg, "LineArtPreprocessor"):
        return "LineArtPreprocessor"

    print(
        "[stylize] WARNING: 'LineArtPreprocessor' node not found in ComfyUI. "
        "Falling back to 'CannyEdgePreprocessor' "
        f"(low_threshold={cfg['CANNY_LOW_THRESHOLD']}, "
        f"high_threshold={cfg['CANNY_HIGH_THRESHOLD']}).\n"
        "           For better illustration results, install the "
        "comfyui_controlnet_aux custom node pack:\n"
        "           https://github.com/Fannovel16/comfyui_controlnet_aux"
    )
    _swap_to_canny(cfg, workflow)
    return "CannyEdgePreprocessor"


def _apply_config(cfg: dict, workflow: dict, uploaded_name: str) -> dict:
    """Inject the profile's settings into a workflow copy. Returns the copy."""
    wf = json.loads(json.dumps(workflow))  # deep copy

    def node(class_type: str) -> dict | None:
        nid = _find_node(wf, class_type)
        return wf[nid] if nid else None

    if (n := node("CheckpointLoaderSimple")):
        n["inputs"]["ckpt_name"] = cfg["SD_MODEL"]
    if (n := node("LoadImage")):
        n["inputs"]["image"] = uploaded_name
    if (n := node("ControlNetLoader")):
        n["inputs"]["control_net_name"] = cfg["CONTROLNET_MODEL"]
    if (n := node("ControlNetApply")):
        n["inputs"]["strength"] = cfg["CONTROLNET_STRENGTH"]

    # CLIPTextEncode appears twice; match on title to assign pos/neg.
    for _nid, n in wf.items():
        if n.get("class_type") != "CLIPTextEncode":
            continue
        title = (n.get("_meta") or {}).get("title", "").lower()
        if "negative" in title:
            n["inputs"]["text"] = cfg["NEGATIVE_PROMPT"]
        else:
            n["inputs"]["text"] = cfg["POSITIVE_PROMPT"]

    if (n := node("KSampler")):
        n["inputs"]["steps"] = cfg["STEPS"]
        n["inputs"]["cfg"] = cfg["CFG_SCALE"]
        n["inputs"]["sampler_name"] = cfg["SAMPLER_NAME"]
        n["inputs"]["scheduler"] = cfg["SCHEDULER"]
        n["inputs"]["denoise"] = cfg["DENOISE_STRENGTH"]
        n["inputs"]["seed"] = cfg["SEED"]

    return wf


def _upload_image(cfg: dict, path: str) -> str:
    """Upload a local image to ComfyUI's input dir. Returns the stored name."""
    boundary = uuid.uuid4().hex
    filename = os.path.basename(path)
    with open(path, "rb") as fh:
        file_data = fh.read()

    body = []
    body.append(f"--{boundary}".encode())
    body.append(
        f'Content-Disposition: form-data; name="image"; filename="{filename}"'.encode()
    )
    body.append(b"Content-Type: image/png")
    body.append(b"")
    body.append(file_data)
    body.append(f"--{boundary}".encode())
    body.append('Content-Disposition: form-data; name="overwrite"'.encode())
    body.append(b"")
    body.append(b"true")
    body.append(f"--{boundary}--".encode())
    body.append(b"")
    payload = b"\r\n".join(body)

    req = urllib.request.Request(
        _url(cfg, "/upload/image"),
        data=payload,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())
    name = data.get("name", filename)
    subfolder = data.get("subfolder", "")
    return os.path.join(subfolder, name) if subfolder else name


def _queue_prompt(cfg: dict, workflow: dict, client_id: str) -> str:
    payload = json.dumps({"prompt": workflow, "client_id": client_id}).encode()
    req = urllib.request.Request(
        _url(cfg, "/prompt"),
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise ComfyUIError(f"/prompt rejected the workflow: {detail}") from exc
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        raise ComfyUIError(f"No prompt_id in response: {data}")
    return prompt_id


def _wait_for_history(cfg: dict, prompt_id: str) -> dict:
    deadline = time.time() + cfg["FRAME_TIMEOUT_SECONDS"]
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                _url(cfg, f"/history/{prompt_id}"), timeout=15
            ) as resp:
                hist = json.loads(resp.read().decode())
        except Exception:
            hist = {}
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise ComfyUIError(f"ComfyUI reported an error: {status}")
            if entry.get("outputs"):
                return entry
        time.sleep(cfg["POLL_INTERVAL_SECONDS"])
    raise ComfyUIError(f"Timed out waiting for prompt {prompt_id}.")


def _download_first_image(cfg: dict, history_entry: dict, dest_path: str) -> None:
    images = []
    for node_output in history_entry.get("outputs", {}).values():
        for img in node_output.get("images", []):
            images.append(img)
    if not images:
        raise ComfyUIError("No images in the ComfyUI output.")

    img = images[0]
    params = urllib.parse.urlencode({
        "filename": img["filename"],
        "subfolder": img.get("subfolder", ""),
        "type": img.get("type", "output"),
    })
    with urllib.request.urlopen(_url(cfg, f"/view?{params}"), timeout=60) as resp:
        data = resp.read()
    with open(dest_path, "wb") as fh:
        fh.write(data)


def _apply_color_correction(cfg: dict, output_frame_path: str) -> None:
    """Boost saturation + contrast on a saved frame, per the profile's grade."""
    if not cfg.get("COLOR_CORRECTION"):
        return
    from PIL import Image, ImageEnhance

    img = Image.open(output_frame_path)
    img = ImageEnhance.Color(img).enhance(cfg["SATURATION_BOOST"])
    img = ImageEnhance.Contrast(img).enhance(cfg["CONTRAST_BOOST"])
    img.save(output_frame_path)


def _log_failure(cfg: dict, frame_name: str, error: str) -> None:
    with open(cfg["FAILED_FRAMES_LOG"], "a", encoding="utf-8") as fh:
        fh.write(f"{frame_name}\t{error}\n")


def stylize_frames(cfg: dict, force: bool = False) -> tuple[int, int]:
    """Stylize every frame. Returns (success_count, fail_count).

    Resume by default: frames already present in STYLIZED_DIR are skipped.
    With force=True, existing stylized frames are deleted first so every frame
    is re-rendered from scratch.
    """
    _require_comfyui(cfg)

    os.makedirs(cfg["STYLIZED_DIR"], exist_ok=True)

    if force:
        removed = 0
        for f in glob.glob(os.path.join(cfg["STYLIZED_DIR"], "frame_*.png")):
            os.remove(f)
            removed += 1
        if removed:
            print(f"[stylize] force=True: cleared {removed} cached stylized frames.")

    template = _load_workflow_template(cfg)

    # One-time preprocessor capability check (not per frame). Mutates the
    # template, which _apply_config deep-copies for every frame, so the swap
    # propagates to all submissions.
    preprocessor = ensure_preprocessor(cfg, template)
    print(f"[stylize] Using preprocessor: {preprocessor}")

    client_id = uuid.uuid4().hex

    frames = sorted(glob.glob(os.path.join(cfg["FRAMES_DIR"], "frame_*.png")))
    if not frames:
        raise ComfyUIError(
            f"No frames found in {cfg['FRAMES_DIR']}. Run extract_frames first."
        )

    success = 0
    failed = 0
    total = len(frames)

    for idx, frame_path in enumerate(frames, start=1):
        name = os.path.basename(frame_path)
        dest = os.path.join(cfg["STYLIZED_DIR"], name)

        if os.path.exists(dest):
            print(f"[stylize] ({idx}/{total}) {name} already done -- skip.")
            success += 1
            continue

        try:
            uploaded = _upload_image(cfg, frame_path)
            wf = _apply_config(cfg, template, uploaded)
            prompt_id = _queue_prompt(cfg, wf, client_id)
            entry = _wait_for_history(cfg, prompt_id)
            _download_first_image(cfg, entry, dest)
            _apply_color_correction(cfg, dest)
            success += 1
            print(f"[stylize] ({idx}/{total}) {name} -> done.")
        except Exception as exc:  # noqa: BLE001 - we want to keep going
            failed += 1
            print(f"[stylize] ({idx}/{total}) {name} FAILED: {exc}")
            _log_failure(cfg, name, str(exc))

        if idx < total:
            time.sleep(cfg["FRAME_DELAY_SECONDS"])

    print(f"[stylize] Complete. {success} ok, {failed} failed.")
    if failed:
        print(f"[stylize] See {cfg['FAILED_FRAMES_LOG']} for details.")
    return success, failed


if __name__ == "__main__":
    import sys
    from config import ensure_dirs, load_profile, resolve_paths

    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 stylize_frames.py <input_video> [profile]")
    _cfg = load_profile(sys.argv[2] if len(sys.argv) > 2 else "anime")
    resolve_paths(_cfg, sys.argv[1])
    ensure_dirs(_cfg)
    stylize_frames(_cfg)
