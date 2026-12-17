#!/usr/bin/env python3
"""YOLOv8 helpers: Police Car + Emergency Lights + NYPD Livery."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO_ROOT / "config" / "police_yolo_models_v1.json"

try:
    from ultralytics import YOLO  # type: ignore

    HAS_ULTRALYTICS = True
except ImportError:
    YOLO = None
    HAS_ULTRALYTICS = False

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    np = None
    HAS_NUMPY = False


@dataclass
class FrameYoloScores:
    police_car: float = 0.0
    emergency_lights: float = 0.0
    nypd_livery: float = 0.0
    labels: list[str] = field(default_factory=list)

    @property
    def combined(self) -> float:
        # Weighted sum from config applied in scorer; default blend here.
        if self.police_car <= 0:
            return 0.0
        light_or_livery = max(self.emergency_lights, self.nypd_livery)
        return min(1.0, self.police_car * 0.45 + self.emergency_lights * 0.3 + self.nypd_livery * 0.25)

    def reason_snippet(self) -> str:
        parts = []
        if self.police_car > 0:
            parts.append(f"police_car={self.police_car:.2f}")
        if self.emergency_lights > 0:
            parts.append(f"emergency_lights={self.emergency_lights:.2f}")
        if self.nypd_livery > 0:
            parts.append(f"nypd_livery={self.nypd_livery:.2f}")
        return "yolo:" + ",".join(parts) if parts else ""


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or DEFAULT_CONFIG
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def _norm_name(name: str) -> str:
    return name.lower().replace("-", " ").replace("_", " ").strip()


def _match_class(name: str, aliases: list[str]) -> bool:
    n = _norm_name(name)
    for a in aliases:
        if _norm_name(a) in n or n in _norm_name(a):
            return True
    return False


class PoliceYoloStack:
    """Loads per-class or combined YOLOv8 weights from config."""

    def __init__(self, config: dict[str, Any], *, conf: float | None = None):
        if not HAS_ULTRALYTICS:
            raise RuntimeError(
                "ultralytics not installed. Run: pip install ultralytics"
            )
        self.config = config
        self.conf = float(conf if conf is not None else config.get("default_conf", 0.35))
        self.models_dir = Path(config.get("models_dir", REPO_ROOT / "models" / "yolov8"))
        self.class_cfg = config.get("classes", {})
        self.fusion = config.get("fusion", {})
        self._models: dict[str, Any] = {}
        self._combined: Any | None = None
        self._load()

    def _resolve(self, rel: str) -> Path:
        p = Path(rel)
        if p.is_file():
            return p
        return self.models_dir / rel

    def _load(self) -> None:
        combined = self.config.get("combined_model", {})
        if combined.get("enabled"):
            w = self._resolve(combined["weights"])
            if w.is_file():
                self._combined = YOLO(str(w))
                return
        for key, spec in self.class_cfg.items():
            w = self._resolve(spec.get("weights", ""))
            if w.is_file():
                self._models[key] = YOLO(str(w))

    def available(self) -> bool:
        return self._combined is not None or bool(self._models)

    def missing_weights(self) -> list[str]:
        missing: list[str] = []
        combined = self.config.get("combined_model", {})
        if combined.get("enabled"):
            if not self._resolve(combined["weights"]).is_file():
                missing.append(str(combined["weights"]))
            return missing
        for key, spec in self.class_cfg.items():
            if not self._resolve(spec.get("weights", "")).is_file():
                missing.append(f"{key}:{spec.get('weights')}")
        return missing

    def _apply_boxes(self, result: Any, class_map: dict[str, list[str]]) -> FrameYoloScores:
        out = FrameYoloScores()
        if result is None or result.boxes is None:
            return out
        names = result.names or {}
        for box in result.boxes:
            cls_id = int(box.cls[0]) if hasattr(box.cls, "__len__") else int(box.cls)
            conf = float(box.conf[0]) if hasattr(box.conf, "__len__") else float(box.conf)
            label = names.get(cls_id, str(cls_id))
            for target, aliases in class_map.items():
                if _match_class(label, aliases):
                    cur = getattr(out, target, 0.0)
                    setattr(out, target, max(cur, conf))
                    if label not in out.labels:
                        out.labels.append(label)
        return out

    def score_frame(self, frame: Any) -> FrameYoloScores:
        if frame is None:
            return FrameYoloScores()

        if self._combined is not None:
            cmap = self.config.get("combined_model", {}).get("class_map", self.class_cfg)
            alias_map = {
                k: (v if isinstance(v, list) else v.get("aliases", []))
                for k, v in cmap.items()
            }
            res = self._combined(frame, conf=self.conf, verbose=False)[0]
            scored = self._apply_boxes(res, alias_map)
            return self._apply_fusion(scored)

        merged = FrameYoloScores()
        for key, model in self._models.items():
            spec = self.class_cfg.get(key, {})
            aliases = spec.get("aliases", [key])
            res = model(frame, conf=self.conf, verbose=False)[0]
            partial = self._apply_boxes(res, {key: aliases})
            setattr(merged, key, getattr(partial, key))
            merged.labels.extend(partial.labels)

        return self._apply_fusion(merged)

    def _apply_fusion(self, scored: FrameYoloScores) -> FrameYoloScores:
        """Optional gates: need police_car + (lights or livery)."""
        if not self.fusion:
            return scored
        if self.fusion.get("require_police_car") and scored.police_car <= 0:
            return FrameYoloScores()
        if self.fusion.get("require_any_light_or_livery"):
            if scored.emergency_lights <= 0 and scored.nypd_livery <= 0:
                return FrameYoloScores()
        # Recompute combined with config weights.
        total_w = 0.0
        acc = 0.0
        for key, spec in self.class_cfg.items():
            w = float(spec.get("weight_in_score", 0.33))
            acc += getattr(scored, key, 0.0) * w
            total_w += w
        if total_w > 0:
            comb = acc / total_w
            min_sc = float(self.fusion.get("min_frame_score", 0.0))
            if comb < min_sc:
                return FrameYoloScores()
        return scored


def score_frame_array(frame_bgr: Any, stack: PoliceYoloStack) -> FrameYoloScores:
    return stack.score_frame(frame_bgr)
