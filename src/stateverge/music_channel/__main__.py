"""CLI: python -m stateverge.music_channel <command>"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure repo root agents/ and src/ are importable
_CODE_ROOT = Path(__file__).resolve().parents[3]
_SRC = _CODE_ROOT / "src"
for p in (_CODE_ROOT, _SRC):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)

from agents.music_channel import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
