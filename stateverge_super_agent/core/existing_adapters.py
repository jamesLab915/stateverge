"""Existing StateVerge system adapter registry — READ-ONLY discovery only (Step 1)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from stateverge_super_agent.core.paths import REPO_ROOT


@dataclass
class ExistingAdapter:
    adapter_id: str
    label: str
    entry: str
    status: str  # FOUND | MISSING | AMBIGUOUS
    access: str = "READ_ONLY"
    notes: str = ""


ADAPTERS: list[ExistingAdapter] = [
    ExistingAdapter(
        "music_label_agent",
        "Music Label Agent",
        "scripts/music_label_agent.py",
        "FOUND",
        notes="Primary AI_MUSIC adapter target",
    ),
    ExistingAdapter(
        "trend_drive_pipeline",
        "Trend Drive Pipeline",
        "scripts/trend_drive/run_pipeline.py",
        "FOUND",
    ),
    ExistingAdapter(
        "suno_pipeline",
        "Suno Pipeline DB",
        "suno_pipeline/data/suno.db",
        "FOUND",
    ),
    ExistingAdapter(
        "music_library",
        "Music Library SQLite",
        "stateverge-music-library/data/music_library.db",
        "FOUND",
    ),
    ExistingAdapter(
        "vanishing_trades",
        "Vanishing Trades",
        "vanishing_trades/main.py",
        "FOUND",
        notes="step1-step8 + quality_gate/review/deliver; DOCUMENTATION_DRIFT=TRUE",
    ),
    ExistingAdapter(
        "geo",
        "Geo Understand",
        "src/stateverge/geo/cli.py",
        "FOUND",
    ),
    ExistingAdapter(
        "auto_caption",
        "GPS Auto Caption",
        "scripts/auto_caption/auto_caption.py",
        "FOUND",
    ),
    ExistingAdapter(
        "youtube_analytics",
        "Autonomous YouTube Analytics",
        "src/stateverge/autonomous/youtube_analytics.py",
        "FOUND",
    ),
    ExistingAdapter(
        "fastapi_studio",
        "Studio Dashboard (FastAPI)",
        "src/studio_dashboard/app.py",
        "FOUND",
        notes="FASTAPI_STUDIO=CONFIRMED; FLASK_UI=NOT_FOUND",
    ),
    ExistingAdapter(
        "flask_batch_ui",
        "Flask Batch UI",
        "",
        "MISSING",
        notes="FLASK_UI=NOT_FOUND — do not invent Flask",
    ),
]


def discover_adapters() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for a in ADAPTERS:
        row = asdict(a)
        if a.entry:
            path = Path(a.entry)
            if not path.is_absolute():
                path = REPO_ROOT / path
            row["path_exists"] = path.exists()
            if a.status == "FOUND" and not path.exists():
                row["status"] = "MISSING"
                row["notes"] = (row.get("notes") or "") + " | path missing at boot"
        else:
            row["path_exists"] = False
        rows.append(row)
    return rows
