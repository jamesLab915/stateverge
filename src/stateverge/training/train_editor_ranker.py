"""Train editor ranker from scene_dna / editor_decisions (lightweight, no GPU)."""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.editor.db import EditorDB

NUM_KEYS = (
    "visual_quality",
    "sharpness",
    "blur",
    "shake",
    "exposure",
    "darkness",
    "motion_score",
    "vehicle_motion",
    "stationary_probability",
    "geo_confidence",
    "duplicate_similarity",
    "continuity_score",
    "interest_score",
    "technical_score",
    "edit_score",
    "geo_story_value",
    "duration",
)

SCENE_TYPES = ("street", "highway", "bridge", "tunnel", "park", "water", "unknown")
DAY_NIGHT = ("day", "night", "dusk", "unknown")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _label_score(label: str | None) -> float | None:
    lab = str(label or "").upper().strip()
    if lab in ("KEEP", "PROTECTED"):
        return 1.0
    if lab == "SHORTEN":
        return 0.5
    if lab == "REMOVE":
        return 0.0
    return None


def _one_hot(value: str | None, vocab: tuple[str, ...], prefix: str) -> dict[str, float]:
    v = str(value or "unknown").lower().strip() or "unknown"
    if v not in vocab:
        v = "unknown"
    return {f"{prefix}_{k}": (1.0 if k == v else 0.0) for k in vocab}


def _feat_vec(row: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    for k in NUM_KEYS:
        raw = row.get(k)
        try:
            out[k] = float(raw) if raw is not None else 0.0
        except (TypeError, ValueError):
            out[k] = 0.0
        # normalize typical 0-100 scores to 0-1
        if k != "duration" and out[k] > 1.5:
            out[k] = out[k] / 100.0
        if k == "duration":
            out[k] = min(max(out[k] / 30.0, 0.0), 2.0)
    out.update(_one_hot(row.get("scene_type"), SCENE_TYPES, "scene"))
    out.update(_one_hot(row.get("day_night"), DAY_NIGHT, "tod"))
    return out


def _load_samples_from_scene_dna(db: EditorDB) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT asset_id, segment_id, decision, model_version, created_at,
                   visual_quality, sharpness, blur, shake, exposure, darkness,
                   motion_score, vehicle_motion, stationary_probability,
                   scene_type, day_night, geo_confidence, duplicate_similarity,
                   continuity_score, interest_score, technical_score, edit_score,
                   geo_story_value, duration, features_json
            FROM scene_dna
            """
        ).fetchall()
    for r in rows:
        d = dict(r)
        y = _label_score(d.get("decision"))
        if y is None:
            continue
        # merge sparse features_json numeric extras
        try:
            extra = json.loads(d.get("features_json") or "{}")
        except json.JSONDecodeError:
            extra = {}
        if isinstance(extra, dict):
            for k, v in extra.items():
                if k not in d and isinstance(v, (int, float)):
                    d[k] = v
        samples.append(
            {
                "asset_id": d.get("asset_id"),
                "segment_id": d.get("segment_id"),
                "model_version": d.get("model_version"),
                "label": str(d.get("decision") or "").upper(),
                "y": y,
                "features": _feat_vec(d),
                "created_at": d.get("created_at"),
                "source": "scene_dna",
            }
        )
    return samples


def _load_samples_from_decisions(db: EditorDB) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT asset_id, segment_id, model_version, ai_decision, human_decision,
                   features_json, created_at
            FROM editor_decisions
            ORDER BY id
            """
        ).fetchall()
    for r in rows:
        label = r["human_decision"] or r["ai_decision"]
        y = _label_score(label)
        if y is None:
            continue
        try:
            feats_raw = json.loads(r["features_json"] or "{}")
        except json.JSONDecodeError:
            feats_raw = {}
        if not isinstance(feats_raw, dict):
            feats_raw = {}
        samples.append(
            {
                "asset_id": r["asset_id"],
                "segment_id": r["segment_id"],
                "model_version": r["model_version"],
                "label": str(label or "").upper(),
                "y": y,
                "features": _feat_vec(feats_raw),
                "created_at": r["created_at"],
                "source": "editor_decisions",
            }
        )
    return samples


def load_training_samples(*, prefer_scene_dna: bool = True) -> list[dict[str, Any]]:
    db = EditorDB()
    if prefer_scene_dna:
        samples = _load_samples_from_scene_dna(db)
        if len(samples) >= 20:
            return samples
    return _load_samples_from_decisions(db)


def _feature_keys(samples: list[dict[str, Any]]) -> list[str]:
    keys: set[str] = set()
    for s in samples:
        keys.update((s.get("features") or {}).keys())
    return sorted(keys)


def _dot(weights: dict[str, float], feats: dict[str, float], bias: float) -> float:
    s = bias
    for k, w in weights.items():
        s += w * float(feats.get(k, 0.0))
    return s


def _sigmoid(x: float) -> float:
    if x >= 30:
        return 1.0
    if x <= -30:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def _fit_logistic(
    train: list[dict[str, Any]],
    keys: list[str],
    *,
    epochs: int = 24,
    lr: float = 0.5,
) -> tuple[dict[str, float], float]:
    """Binary logistic: KEEP/PROTECTED=1, REMOVE=0; SHORTEN treated as 0.35 soft target."""
    weights = {k: 0.0 for k in keys}
    # strong prior on edit_score / technical / interest when present
    for prior, w0 in (("edit_score", 1.2), ("technical_score", 0.6), ("interest_score", 0.4), ("blur", -0.5), ("shake", -0.4)):
        if prior in weights:
            weights[prior] = w0
    bias = -0.1
    # class balance weights
    n_pos = sum(1 for s in train if float(s["y"]) >= 0.6)
    n_neg = sum(1 for s in train if float(s["y"]) <= 0.4)
    n_pos = max(n_pos, 1)
    n_neg = max(n_neg, 1)
    n = max(len(train), 1)
    for _ in range(epochs):
        for s in train:
            feats = s["features"]
            y_raw = float(s["y"])
            if y_raw >= 0.6:
                y = 1.0
                cw = n / (2.0 * n_pos)
            elif y_raw <= 0.4:
                y = 0.0
                cw = n / (2.0 * n_neg)
            else:
                y = 0.35
                cw = 0.5
            p = _sigmoid(_dot(weights, feats, bias))
            err = (p - y) * cw
            for k in keys:
                weights[k] -= lr * err * float(feats.get(k, 0.0)) / n
            bias -= lr * err / n
    weights = {k: round(v, 6) for k, v in weights.items()}
    return weights, round(bias, 6)


def _predict_label(score: float) -> str:
    if score >= 0.55:
        return "KEEP"
    if score >= 0.40:
        return "SHORTEN"
    return "REMOVE"


def _accuracy(samples: list[dict[str, Any]], weights: dict[str, float], bias: float) -> float:
    """3-way accuracy (PROTECTED counted as KEEP)."""
    if not samples:
        return 0.0
    ok = 0
    for s in samples:
        p = _sigmoid(_dot(weights, s["features"], bias))
        pred = _predict_label(p)
        truth = str(s.get("label") or "").upper()
        if truth == "PROTECTED":
            truth = "KEEP"
        if pred == truth:
            ok += 1
    return ok / len(samples)


def _binary_keep_acc(samples: list[dict[str, Any]], weights: dict[str, float], bias: float) -> float:
    """KEEP/PROTECTED vs REMOVE (SHORTEN ignored for binary metric)."""
    n = 0
    ok = 0
    for s in samples:
        lab = str(s.get("label") or "").upper()
        if lab == "SHORTEN":
            continue
        want_keep = lab in ("KEEP", "PROTECTED")
        p = _sigmoid(_dot(weights, s["features"], bias))
        pred_keep = p >= 0.5
        n += 1
        if pred_keep == want_keep:
            ok += 1
    return (ok / n) if n else 0.0


def train_editor_ranker(
    *,
    dataset_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    min_train_rows: int = 40,
    holdout_ratio: float = 0.2,
    seed: int = 42,
) -> dict[str, Any]:
    """Fit a lightweight logistic ranker; write candidate model JSON when out_dir set."""
    samples = load_training_samples(prefer_scene_dna=True)
    if dataset_path:
        # also persist preference export shape for audit
        path = Path(dataset_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        export = {
            "schema": "editor_preference_v1",
            "samples": [
                {
                    "asset_id": s.get("asset_id"),
                    "segment_id": s.get("segment_id"),
                    "model_version": s.get("model_version"),
                    "label": s.get("label"),
                    "features": s.get("features"),
                    "created_at": s.get("created_at"),
                    "source": s.get("source"),
                }
                for s in samples
            ],
            "count": len(samples),
            "exported_at": _utc(),
        }
        path.write_text(json.dumps(export, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if len(samples) < int(min_train_rows):
        return {
            "ok": False,
            "error_code": "UNDERPOWERED",
            "status": "keep_base_underpowered",
            "n_samples": len(samples),
            "min_train_rows": min_train_rows,
            "dataset_path": str(dataset_path) if dataset_path else None,
            "out_dir": str(out_dir) if out_dir else None,
            "at": _utc(),
        }

    rng = random.Random(int(seed))
    shuffled = list(samples)
    rng.shuffle(shuffled)
    n_hold = max(1, int(len(shuffled) * float(holdout_ratio)))
    holdout = shuffled[:n_hold]
    train = shuffled[n_hold:] or shuffled
    keys = _feature_keys(train)
    weights, bias = _fit_logistic(train, keys)

    train_acc = _accuracy(train, weights, bias)
    hold_acc = _accuracy(holdout, weights, bias)
    bin_acc = _binary_keep_acc(holdout, weights, bias)

    version = f"editor_ranker_lr_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    model = {
        "ok": True,
        "status": "fitted",
        "ranker_version": version,
        "model_type": "logistic_weights_v1",
        "n_samples": len(samples),
        "n_train": len(train),
        "n_holdout": len(holdout),
        "feature_keys": keys,
        "weights": weights,
        "bias": bias,
        "metrics": {
            "train_accuracy": round(train_acc, 4),
            "holdout_accuracy": round(hold_acc, 4),
            "holdout_binary_keep_acc": round(bin_acc, 4),
        },
        "targets": ["KEEP_SHORTEN_REMOVE_rank", "opening_rank"],
        "trained_at": _utc(),
        "dataset_path": str(dataset_path) if dataset_path else None,
    }

    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        cand = out / "editor_ranker_candidate.json"
        cand.write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        model["candidate_path"] = str(cand)

    return model


def score_segment(model: dict[str, Any], features: dict[str, Any]) -> dict[str, Any]:
    weights = model.get("weights") if isinstance(model.get("weights"), dict) else {}
    bias = float(model.get("bias") or 0.0)
    feats = _feat_vec(features)
    p = _sigmoid(_dot(weights, feats, bias))
    return {"score": round(p, 4), "decision": _predict_label(p)}


if __name__ == "__main__":
    print(json.dumps(train_editor_ranker(out_dir=None), indent=2))
