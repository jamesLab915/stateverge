"""All grading thresholds live here — nothing hardcoded elsewhere (per the
original JEV plan's rule 5: "所有 threshold 必须集中在 thresholds.py")."""
from __future__ import annotations

GRADE_S = "S"
GRADE_A = "A"
GRADE_B = "B"
GRADE_IGNORE = "IGNORE"

IMPORTANCE_S = 8.0
IMPORTANCE_A = 6.0
IMPORTANCE_B = 4.0

CONFIDENCE_S = 0.80
CONFIDENCE_A = 0.65
CONFIDENCE_B = 0.50

CN_VALUE_S = 7.0  # 中文受众价值 0-10
CN_VALUE_A = 5.0


def grade(*, importance: float, confidence: float, cn_audience_value: float,
          is_duplicate: bool) -> tuple[str, str]:
    """Returns (grade, reason)."""
    if is_duplicate:
        return GRADE_IGNORE, "duplicate_of_existing_coverage"

    if importance >= IMPORTANCE_S and confidence >= CONFIDENCE_S and cn_audience_value >= CN_VALUE_S:
        return GRADE_S, f"importance={importance} confidence={confidence} cn_value={cn_audience_value} all above S-tier"
    if importance >= IMPORTANCE_A and confidence >= CONFIDENCE_A and cn_audience_value >= CN_VALUE_A:
        return GRADE_A, f"importance={importance} confidence={confidence} cn_value={cn_audience_value} above A-tier"
    if importance >= IMPORTANCE_B and confidence >= CONFIDENCE_B:
        return GRADE_B, f"importance={importance} confidence={confidence} worth watching, not yet actionable"
    return GRADE_IGNORE, f"importance={importance} confidence={confidence} cn_value={cn_audience_value} below B-tier"
