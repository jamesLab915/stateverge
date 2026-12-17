"""Package-root path helpers for STATEVERGE_SUPER_AGENT."""

from __future__ import annotations

from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PACKAGE_ROOT.parent
CONFIGS_DIR = PACKAGE_ROOT / "configs"
MEMORY_DIR = PACKAGE_ROOT / "memory"
EVIDENCE_DIR = PACKAGE_ROOT / "evidence"
REPORTS_DIR = PACKAGE_ROOT / "reports"
SCHEMAS_DIR = PACKAGE_ROOT / "schemas"
