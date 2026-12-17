"""Human review package assembler."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.editor.config import artifacts_dir, load_editor_config


REVIEW_OPTIONS = [
    "APPROVE",
    "opening_wrong",
    "cut_too_aggressive",
    "cut_too_slow",
    "bad_transition",
    "important_scene_removed",
    "boring_scene_kept",
    "continuity_problem",
    "other",
]


def build_review_package(
    *,
    asset_id: str,
    files: dict[str, Path | None],
    meta: dict[str, Any],
) -> Path:
    cfg = load_editor_config()
    root = repo_root() / "artifacts" / "editor_v2" / "review" / asset_id
    root.mkdir(parents=True, exist_ok=True)

    copied = {}
    for key, src in files.items():
        if not src:
            continue
        p = Path(src)
        if not p.is_file():
            continue
        dest = root / p.name
        if key == "preview":
            dest = root / "EDITOR_V2_PREVIEW.mp4"
        if p.resolve() != dest.resolve():
            shutil.copy2(p, dest)
        copied[key] = str(dest)

    form = {
        "asset_id": asset_id,
        "options": REVIEW_OPTIONS,
        "decision": None,
        "timestamp": None,
        "human_comment": "",
        "meta": meta,
        "files": copied,
        "instructions": "Set decision to APPROVE or one of the issue codes; add timestamp + comment.",
    }
    (root / "review_form.json").write_text(json.dumps(form, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return root
