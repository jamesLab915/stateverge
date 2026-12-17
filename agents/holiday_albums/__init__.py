"""StateVerge holiday-album template.

A reusable, config-driven pipeline for producing long-form (2h) holiday music
videos on the English StateVerge Music channel:

  raw holiday prompt  ->  structured variant spec
                      ->  song-count plan (fill target duration)
                      ->  Suno generation packets (style + structure + negatives)
                      ->  AI holiday image pool + ferry footage mix (70% / 30%)
                      ->  twinkle/flicker overlay
                      ->  thumbnail + YouTube metadata

Drop a new holiday by pasting its prompt block(s) into the config (or via
``spec.parse_prompt_block``); everything downstream is generic.
"""
from __future__ import annotations

from agents.holiday_albums.spec import (
    DEFAULT_CONFIG_PATH,
    HolidayConfig,
    SongPlan,
    Variant,
    load_config,
    parse_prompt_block,
)

__all__ = [
    "DEFAULT_CONFIG_PATH",
    "HolidayConfig",
    "SongPlan",
    "Variant",
    "load_config",
    "parse_prompt_block",
]
