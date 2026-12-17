"""Minimal, dependency-light client for the ComfyUI HTTP API.

Uses `requests` if available, else falls back to urllib. Provides the handful
of calls the stylizer needs: health check, node introspection, image upload,
prompt submission, history polling, and result download.
"""

from __future__ import annotations

import json
import os
import time
import uuid

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

import urllib.error
import urllib.parse
import urllib.request


class ComfyError(RuntimeError):
    pass


class ComfyClient:
    def __init__(self, url: str, timeout: float = 1200.0, poll_interval: float = 1.0):
        self.base = url.rstrip("/")
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.client_id = uuid.uuid4().hex

    # ---- low-level helpers ---------------------------------------------
    def _u(self, path: str) -> str:
        return self.base + path

    def _get_json(self, path: str, timeout: float = 15.0) -> dict:
        if requests is not None:
            r = requests.get(self._u(path), timeout=timeout)
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            return r.json()
        try:
            with urllib.request.urlopen(self._u(path), timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {}
            raise

    # ---- public API -----------------------------------------------------
    def reachable(self) -> bool:
        try:
            self._get_json("/system_stats", timeout=5)
            return True
        except Exception:
            return False

    def has_node(self, node_class: str) -> bool:
        """True if the given node class is registered in ComfyUI."""
        try:
            data = self._get_json(f"/object_info/{node_class}")
        except Exception:
            return True  # be permissive; /prompt will validate for real
        return bool(data) and node_class in data

    def upload_image(self, path: str, overwrite: bool = True) -> str:
        """Upload a local image into ComfyUI's input dir. Returns stored name."""
        filename = os.path.basename(path)
        if requests is not None:
            with open(path, "rb") as fh:
                files = {"image": (filename, fh, "image/png")}
                data = {"overwrite": "true" if overwrite else "false"}
                r = requests.post(self._u("/upload/image"), files=files,
                                  data=data, timeout=120)
            r.raise_for_status()
            j = r.json()
        else:
            j = self._upload_urllib(path, filename, overwrite)
        name = j.get("name", filename)
        sub = j.get("subfolder", "")
        return os.path.join(sub, name) if sub else name

    def _upload_urllib(self, path: str, filename: str, overwrite: bool) -> dict:
        boundary = uuid.uuid4().hex
        with open(path, "rb") as fh:
            file_data = fh.read()
        parts = [
            f"--{boundary}".encode(),
            f'Content-Disposition: form-data; name="image"; filename="{filename}"'.encode(),
            b"Content-Type: image/png", b"", file_data,
            f"--{boundary}".encode(),
            b'Content-Disposition: form-data; name="overwrite"', b"",
            (b"true" if overwrite else b"false"),
            f"--{boundary}--".encode(), b"",
        ]
        body = b"\r\n".join(parts)
        req = urllib.request.Request(
            self._u("/upload/image"), data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())

    def queue_prompt(self, graph: dict) -> str:
        payload = json.dumps({"prompt": graph, "client_id": self.client_id}).encode()
        if requests is not None:
            r = requests.post(self._u("/prompt"), data=payload,
                              headers={"Content-Type": "application/json"}, timeout=60)
            if r.status_code >= 400:
                raise ComfyError(f"/prompt rejected: {r.text}")
            j = r.json()
        else:
            req = urllib.request.Request(
                self._u("/prompt"), data=payload,
                headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    j = json.loads(resp.read().decode())
            except urllib.error.HTTPError as exc:
                raise ComfyError(f"/prompt rejected: {exc.read().decode(errors='replace')}") from exc
        pid = j.get("prompt_id")
        if not pid:
            raise ComfyError(f"No prompt_id in response: {j}")
        return pid

    def wait(self, prompt_id: str) -> dict:
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            hist = {}
            try:
                hist = self._get_json(f"/history/{prompt_id}")
            except Exception:
                pass
            if prompt_id in hist:
                entry = hist[prompt_id]
                status = entry.get("status", {})
                if status.get("status_str") == "error":
                    raise ComfyError(f"ComfyUI error: {status}")
                if entry.get("outputs"):
                    return entry
            time.sleep(self.poll_interval)
        raise ComfyError(f"Timed out waiting for prompt {prompt_id}")

    def download_first_image(self, entry: dict, dest_path: str) -> None:
        images = [img for out in entry.get("outputs", {}).values()
                  for img in out.get("images", [])]
        if not images:
            raise ComfyError("No images in ComfyUI output")
        img = images[0]
        params = urllib.parse.urlencode({
            "filename": img["filename"],
            "subfolder": img.get("subfolder", ""),
            "type": img.get("type", "output"),
        })
        if requests is not None:
            r = requests.get(self._u(f"/view?{params}"), timeout=120)
            r.raise_for_status()
            data = r.content
        else:
            with urllib.request.urlopen(self._u(f"/view?{params}"), timeout=120) as resp:
                data = resp.read()
        with open(dest_path, "wb") as fh:
            fh.write(data)
