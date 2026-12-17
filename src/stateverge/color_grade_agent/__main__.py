"""Entry: python -m stateverge.color_grade_agent"""
from __future__ import annotations

import sys
from pathlib import Path

_CODE_ROOT = Path(__file__).resolve().parents[3]
_SRC = _CODE_ROOT / "src"
for p in (_CODE_ROOT, _SRC):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)

from stateverge.color_grade_agent.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
