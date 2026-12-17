"""Public source pointers. URLs are entry points only.

Nothing here was fetched in this build. No exam scores, item counts,
or time limits are stored.
"""

from __future__ import annotations

SOURCES: list[dict[str, str]] = [
    {
        "source_id": "lincs",
        "title": "LINCS | Adult Education and Literacy",
        "url": "https://lincs.ed.gov/",
        "publisher": "U.S. Department of Education",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Adult education resource hub. Used only as a bibliography pointer for internal Levels 0–2.",
        "maps_to": "L0,L1,L2",
        "constraint_note": "Page body was not downloaded or copied. No LINCS lesson text is stored.",
    },
    {
        "source_id": "ccr-standards",
        "title": "College and Career Readiness Standards for Adult Education",
        "url": "https://lincs.ed.gov/publications/pdf/CCRStandardsAdultEd.pdf",
        "publisher": "U.S. Department of Education, OCTAE",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Reference pointer for academic reading, writing, and math language in internal Levels 2–4.",
        "maps_to": "L2,L3,L4",
        "constraint_note": "PDF was not downloaded. Standard codes and tables are not reproduced.",
    },
    {
        "source_id": "elp-adult",
        "title": "English Language Proficiency Standards for Adult Education",
        "url": "https://lincs.ed.gov/publications/pdf/elp-standards-adult-ed.pdf",
        "publisher": "U.S. Department of Education, OCTAE",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Reference pointer for adult English development. Internal levels are not ELP levels.",
        "maps_to": "L0,L1,L2",
        "constraint_note": "PDF was not downloaded. Do not relabel internal Level 0-4 as ELP bands.",
    },
    {
        "source_id": "ged-testing-service",
        "title": "GED Testing Service",
        "url": "https://ged.com/",
        "publisher": "GED Testing Service",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Official program home. This platform is not GED Testing Service and is not an authorized test center.",
        "maps_to": "L3",
        "constraint_note": "No passing rules, scores, item counts, or time limits are stored. Do not invent them.",
    },
    {
        "source_id": "usa-learns",
        "title": "USA Learns",
        "url": "https://www.usalearns.org/",
        "publisher": "Sacramento County Office of Education",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Public adult ESL program pointer. No USA Learns lessons, videos, or exercises are copied.",
        "maps_to": "L0,L1,L2",
        "constraint_note": "Site was not mirrored. All Academy exercises are original.",
    },
    {
        "source_id": "community-college-note",
        "title": "U.S. Department of Education",
        "url": "https://www.ed.gov/",
        "publisher": "U.S. Department of Education",
        "date_type": "recorded_not_fetched",
        "date_value": "2026-11-17",
        "scope": "Community college adult education and career training vary by school. No campus catalog is imported.",
        "maps_to": "L4",
        "constraint_note": "Level 4 is internal college-readiness practice, not admission or financial-aid advice.",
    },
]

REQUIRED_SOURCE_FIELDS = (
    "source_id",
    "title",
    "url",
    "publisher",
    "date_type",
    "date_value",
    "scope",
    "maps_to",
    "constraint_note",
)
