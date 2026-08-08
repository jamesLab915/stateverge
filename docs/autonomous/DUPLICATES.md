# Duplicates / Parallel Paths

| Concern | Keep (authoritative) | Deprecate / wrap only |
|---------|---------------------|------------------------|
| Long publish | `nyc_long_daily_build_v1.py` + Studio adapter for DaVinci path | Multiple one-off long builders |
| Shorts | `nyc_hook_short.py` + `shorts_cut_upload_job.py` | Duplicate material scanners |
| Ranker | `driving_value_engine_v1.py` | Ad-hoc filename heuristics in pickers (fallback only) |
| Upload | `youtube_upload.py` + channel direct CLIs | Parallel upload helpers without lineage |
| Learning | `edit_learning_agent_v1.py` + outcomes | Music EN weekly review (pattern only) |
| Strategy | new `data/strategy/current_strategy.json` | Scattered JSON without version history |
| State | new SQLite `data/autonomous/stateverge_autonomous.db` | JSONL ledgers remain append-only audit |

**Rule:** Orchestrator wraps keepers; does not fork second ranker/uploader/Studio.
