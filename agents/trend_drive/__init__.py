"""Trend Drive MV — YouTube research, style briefs, Suno prompts, driving MV."""

from agents.trend_drive.brief_generator import apply_research_to_briefs
from agents.trend_drive.paths import TREND_DRIVE_ROOT, ensure_trend_drive_dirs
from agents.trend_drive.style_brief import (
    brief_to_suno_entry,
    list_style_briefs,
    load_style_brief,
    write_suno_prompts_file,
)
from agents.trend_drive.youtube_research import run_research

__all__ = [
    "TREND_DRIVE_ROOT",
    "apply_research_to_briefs",
    "brief_to_suno_entry",
    "ensure_trend_drive_dirs",
    "list_style_briefs",
    "load_style_brief",
    "run_research",
    "write_suno_prompts_file",
]
