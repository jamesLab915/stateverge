# StateVerge Autonomous OS — Repository Audit

**Date:** 2026-08-08  
**Branch:** `davinci-folder-studio-v1`  
**Principle:** REUSE > WRAP > ADAPT > REFACTOR > REWRITE

## Authoritative modules (NYC Driving)

| Capability | Authoritative path | Notes |
|------------|-------------------|-------|
| Driving value / queues | `scripts/nyc_auto/driving_value_engine_v1.py` | Never uploads; exports queues |
| Edit learning | `scripts/nyc_auto/edit_learning_agent_v1.py` | Outcomes → weights |
| Edit plan contract | `docs/EDIT_PLAN_CONTRACT.md` | schema 1.0 |
| DaVinci adapter | `scripts/nyc_auto/davinci_studio_adapter.py` | Wraps Studio CLI |
| DaVinci Studio v1 | `scripts/davinci_studio/run_davinci_folder_job.py` | **FROZEN** modes |
| Long daily | `scripts/nyc_auto/nyc_long_daily_build_v1.py` | ffmpeg mux path |
| Hook Shorts | `scripts/nyc_auto/nyc_hook_short.py` | Vertical shorts |
| YouTube upload NYC | `scripts/nyc_auto/youtube_upload_direct_nyc.py` | + `youtube_upload.py` |
| Outcome CSV | `scripts/nyc_auto/edit_outcome_ingest.py` | Studio CSV |
| Decision ledger | `scripts/nyc_auto/edit_decision_ledger.py` | JSONL, not DB |
| Autonomy flags | `config/agent_permissions.json` | `autonomy_mode=full` |
| Channel strategy | `config/stateverge_nyc_channel_strategy_v1.json` | Heuristic strategy |
| DJI ingest | `scripts/media/import_dji_sd_cards_to_library.py` | LaunchAgent |

## Gaps vs closed loop

1. No single **asset state machine / SQLite** for NYC lifecycle  
2. No **orchestrator** polling next work item  
3. Strategy scattered (JSON configs + edit_learning); no versioned **strategy memory**  
4. Analytics → learning exists as CSV ingest; no scheduled Analytics API collector  
5. QC not a first-class gate before upload in one pipeline  
6. Lineage youtube_id ↔ edit_plan ↔ source incomplete in DB form  
7. Video understanding is heuristic/name-based + optional frames; no dedicated route model  

## Storage roots

- RAW/DJI: `/Volumes/SV_CACHE/DJI_素材库`, `/Volumes/SV_BACKUP/DJI_素材库`  
- Studio: `/Volumes/SV_CACHE/davinci_studio/`  
- Deliverables: `/Volumes/SV_CACHE/deliverables/`  
- Finished YT: `/Volumes/SV_TRANSFER/ready_to_upload/finished_for_youtube`  

## Safety

- Source media immutable (Studio + adapter already respect this)  
- Do not rewrite Studio modes `ferry_real|driving_music|shorts_cinematic`  
