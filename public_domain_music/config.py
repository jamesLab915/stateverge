"""Paths and constants for Public Domain Chinese Music V1."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = REPO_ROOT / "data" / "public_domain_music"
SOURCES_DIR = DATA_ROOT / "sources"
RIGHTS_DIR = DATA_ROOT / "rights"
DNA_DIR = DATA_ROOT / "music_dna"
BRIEFS_DIR = DATA_ROOT / "song_briefs"
GENERATIONS_DIR = DATA_ROOT / "generations"
SCORES_DIR = DATA_ROOT / "scores"
FINAL_DIR = DATA_ROOT / "final"
REPORTS_DIR = DATA_ROOT / "reports"
DISCOVERY_DIR = REPO_ROOT / "public_domain_music" / "discovery"

AUDIO_ROOT = Path("/Volumes/SV_BACKUP/suno/public_domain_chinese_music_v1")
SUNO_PROMPTS_PATH = GENERATIONS_DIR / "suno_prompts_v1.json"

AUTO_UPLOAD = False
PUBLIC_RELEASE = False
PUBLIC_UPLOAD = False

V1_TARGET_SOURCES = 3
V1_VERSIONS_PER_SOURCE = 3
V1_MIN_VERIFIED_CANDIDATES = 3
V1_MIN_FINAL_SONGS = 3

# Full song — not short loop / clip
MIN_FULL_SONG_SEC = 150
DEFAULT_SUNO_DURATION_SEC = 240
FULL_SONG_PROMPT_SUFFIX = (
    "Complete full-length song, verse-chorus-verse-chorus-bridge-outro, "
    "3-4 minutes, not a short loop, not drums-only fragment, natural ending."
)


def ensure_dirs() -> None:
    for d in (
        SOURCES_DIR,
        RIGHTS_DIR,
        DNA_DIR,
        BRIEFS_DIR,
        GENERATIONS_DIR,
        SCORES_DIR,
        FINAL_DIR,
        REPORTS_DIR,
        AUDIO_ROOT,
    ):
        d.mkdir(parents=True, exist_ok=True)
