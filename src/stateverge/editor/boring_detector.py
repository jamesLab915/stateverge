"""Boring / traffic intelligence — SHORTEN/REMOVE/KEEP/PROTECT (not blind delete)."""

from __future__ import annotations

from typing import Any

from stateverge.editor.config import load_editor_config


def classify_boring(seg: dict[str, Any], *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_editor_config()
    boring_cfg = cfg.get("boring") or {}
    duration = float(seg.get("duration") or 0)
    stationary = float(seg.get("stationary_probability") or 0)
    blur = float(seg.get("blur") or 0)
    shake = float(seg.get("shake") or 0)
    exposure = float(seg.get("exposure") or 50)
    dark = float(seg.get("darkness") or 0)
    st = str(seg.get("scene_type") or "").lower()
    protected = bool(seg.get("continuity_protected") or seg.get("decision") == "PROTECTED")

    tags: list[str] = []
    action = "KEEP"
    reason = "normal"

    if blur >= 85 or shake >= 80:
        tags.append("severe_shake_or_blur")
        action = "REMOVE" if not protected else "SHORTEN"
        reason = "severe technical failure"
    elif dark >= 90 or exposure <= 15:
        tags.append("exposure_failure")
        action = "REMOVE" if not protected else "SHORTEN"
        reason = "extreme darkness/exposure"
    elif stationary >= 70 and duration >= float(boring_cfg.get("stationary_remove_sec", 45)):
        tags.append("long_stationary")
        if protected or st in ("intersection", "bridge", "tunnel"):
            action = "SHORTEN"
            reason = "stationary but continuity-important"
        else:
            action = "REMOVE"
            reason = "long meaningless stationary"
    elif st in ("parking",) and duration >= 15:
        tags.append("parking_wait")
        action = "SHORTEN" if protected else "REMOVE"
        reason = "parking wait"
    elif st in ("traffic",) or (stationary >= 55 and duration >= 20):
        tags.append("traffic_or_red_light")
        if protected or st == "intersection":
            action = "SHORTEN"
            reason = "red light / traffic at important intersection — keep establish"
            # target length
            target = float(boring_cfg.get("red_light_shorten_sec", 8))
            seg = dict(seg)
            seg["shorten_to_sec"] = min(duration, target)
        else:
            action = "SHORTEN"
            reason = "compress traffic"
            ratio = float(boring_cfg.get("traffic_compress_ratio", 0.25))
            seg = dict(seg)
            seg["shorten_to_sec"] = max(3.0, duration * ratio)
    elif float(seg.get("duplicate_similarity") or 0) >= 85:
        tags.append("extreme_repetition")
        action = "SHORTEN" if protected else "REMOVE"
        reason = "highly repetitive road"

    if protected and action == "REMOVE":
        action = "PROTECT"
        reason = f"would remove but protected: {reason}"

    return {
        "boring_tags": tags,
        "boring_action": action,
        "boring_reason": reason,
        "shorten_to_sec": seg.get("shorten_to_sec"),
    }


def apply_boring_pass(segments: list[dict[str, Any]], *, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    out = []
    for seg in segments:
        b = classify_boring(seg, cfg=cfg)
        s = dict(seg)
        s.update(b)
        # Merge into decision without overriding PROTECTED
        if s.get("decision") == "PROTECTED":
            out.append(s)
            continue
        ba = b["boring_action"]
        if ba == "PROTECT":
            s["decision"] = "PROTECTED"
            s["reasons"] = list(s.get("reasons") or []) + [b["boring_reason"]]
        elif ba == "REMOVE" and s.get("decision") != "KEEP":
            s["decision"] = "REMOVE"
            s["reasons"] = list(s.get("reasons") or []) + [b["boring_reason"]]
        elif ba == "SHORTEN":
            if s.get("decision") in ("REMOVE", "SHORTEN", "KEEP"):
                # Don't demote strong KEEP unless very boring
                if s.get("decision") == "KEEP" and float(s.get("edit_score") or 0) >= 70:
                    pass
                else:
                    s["decision"] = "SHORTEN"
                    s["reasons"] = list(s.get("reasons") or []) + [b["boring_reason"]]
                    if b.get("shorten_to_sec"):
                        s["shorten_to_sec"] = b["shorten_to_sec"]
        out.append(s)
    return out
