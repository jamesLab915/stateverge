# StateVerge Holiday Albums — Complete Project Guide

End-to-end pipeline for **11 holidays × 3 variants = 33 two-hour MV albums** (792 songs),
plus the **Christmas Light EN pilot** (8 short albums × 3 songs).

## Quick status

```bash
.venv_audio/bin/python3 scripts/seasonal/holiday_project_status.py
```

## Pipeline stages

| Stage | Command | Output |
|-------|---------|--------|
| Suno batch (one holiday) | `scripts/suno/run_holiday_suno.sh <holiday> --no-wait-enter` | `/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/<slug>/` |
| Suno batch (all pending) | `scripts/seasonal/run_all_holiday_suno.sh` | master log: `data/holiday_albums/_suno_master.log` |
| Catalog register | `scripts/music_library/register_holiday_albums.py` | `data/music_library/en_v2/albums_en.json` |
| Full 2h MV assemble | `scripts/seasonal/assemble_ready_holidays.sh [holiday]` | `…/published/<holiday>/<slug>/` |
| Missing pool images | `scripts/seasonal/prepare_missing_holiday_images.py` | prompts in `data/seasonal/holiday_image_prompts/` |
| Light EN image prompts | `scripts/seasonal/generate_christmas_image_prompts.py` | `data/seasonal/christmas_light_en/prompts/` |

## Current automation (running)

- **Suno master queue**: easter → halloween → … → worship_seasonal (~20h unattended)
- **Christmas MV assemble**: 3 variants × 2h each when audio ready
- After each holiday Suno run, catalog auto-refreshes

## Deliverables layout

| Asset | Location |
|-------|----------|
| Suno inbox (working) | `/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/` |
| Renders + thumbs | `/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1/` |
| **Published MVs** | `/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1/published/` |
| Metadata | `data/holiday_albums/<holiday>/*.youtube.json` |
| Music catalog | `data/music_library/en_v2/albums_en.json` |

## Manual step: YouTube upload

Metadata + thumbnails are pre-generated per variant. Upload using your channel tooling
and the files in `published/<holiday>/<slug>/`.

## Config

`config/stateverge_holiday_albums_v1.json` — 11 holidays, ferry 70% + AI images 30%, 7200s target.
