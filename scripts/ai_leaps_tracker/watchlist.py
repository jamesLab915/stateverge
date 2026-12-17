"""Load and flatten AI future leaders watchlist."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ._paths import WATCHLIST


@dataclass(frozen=True)
class SymbolEntry:
    symbol: str
    bucket: str
    trend_label: str
    tier: str
    catalyst: str = ""


def load_watchlist(path: Path | None = None) -> tuple[dict[str, Any], list[SymbolEntry]]:
    p = path or WATCHLIST
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    entries: list[SymbolEntry] = []
    leaders = raw.get("ai_future_leaders") or {}
    for bucket, block in leaders.items():
        if not isinstance(block, dict):
            continue
        trend_label = str(block.get("trend_label") or bucket)
        symbols = block.get("symbols") or {}
        if not isinstance(symbols, dict):
            continue
        for sym, meta in symbols.items():
            if not isinstance(meta, dict):
                meta = {}
            entries.append(
                SymbolEntry(
                    symbol=str(sym).upper().strip(),
                    bucket=str(bucket),
                    trend_label=trend_label,
                    tier=str(meta.get("tier") or "B").upper(),
                    catalyst=str(meta.get("catalyst") or "").strip(),
                )
            )
    exclude = {str(s).upper() for s in (raw.get("exclude_symbols") or [])}
    entries = [e for e in entries if e.symbol not in exclude]
    return raw, entries
