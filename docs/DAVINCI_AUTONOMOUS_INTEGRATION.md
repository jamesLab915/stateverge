# DaVinci Folder Studio ↔ NYC Driving Autonomous Agent

**Status:** Integration layer v1 (adapter + contract).  
**Constraint:** DaVinci Folder Studio v1 is a **stable production execution layer**.  
Its modes `ferry_real` / `driving_music` / `shorts_cinematic` are **not modified**.

```
RAW VIDEO
→ Video Understanding
→ Driving Value Engine
→ Strategy Brain
→ Edit Plan          ← contract (docs/EDIT_PLAN_CONTRACT.md)
→ DaVinci Adapter    ← scripts/nyc_auto/davinci_studio_adapter.py
→ DaVinci Folder Studio v1   (EXECUTE ONLY)
→ MP4
→ QC → YouTube → Analytics → Learning → Strategy Memory
```

**First principle:** Studio does not think. It executes what the adapter asks via
`--input` / `--mode` / `--output-name`.

---

## STEP 1 — How Studio works today (unchanged)

Entry: [`scripts/davinci_studio/run_davinci_folder_job.py`](../scripts/davinci_studio/run_davinci_folder_job.py)

| CLI | Role |
|-----|------|
| `--input` | Folder of clips (recursive `.mov/.mp4/.m4v`) |
| `--mode` | One of `ferry_real` \| `driving_music` \| `shorts_cinematic` |
| `--output-name` | Basename under `finished_for_youtube/` |
| `--dry-run` | Plan without writing MP4 |

Flow:

1. `MODE_PRESET_MAP[mode]` → audio_mode, volumes, youtube_preset  
2. `render_job.run_job(...)`  
3. `folder_scan` → clips  
4. `timeline_builder.build_timeline_plan` → `timeline_plan.json`  
5. Resolve bridge when available, else ffmpeg normalize/concat  
6. MP4 → `/Volumes/SV_TRANSFER/ready_to_upload/finished_for_youtube/`  
7. Reports under `/Volumes/SV_CACHE/davinci_studio/reports/`  

No upload. No token access. Sources never modified.

---

## STEP 2 — What Autonomous stack already has

| Artifact | Path / module | Gap vs edit_plan |
|----------|---------------|------------------|
| Ranked queues | `data/driving_value/recommended_*.json` | Source pick only |
| Day proposals | `data/edit_agent/proposals/YYYYMMDD.json` | Not a render contract |
| Decision ledger | `data/edit_agent/decisions.jsonl` | Post-publish pick/cut log |
| Clip window model | `data/edit_agent/models/clip_window_v1.json` | Shorts window scores |
| Clean proposal | long daily `clean_proposal.json` | Bad-shot cuts; not wired to Studio |
| Long daily builder | `nyc_long_daily_build_v1.py` | Own ffmpeg mux path (parallel to Studio) |

**Missing before this integration:** a single `edit_plan.json` that both Strategy
and Studio adapter agree on. **No** Studio-ready timeline spec lived in `nyc_auto/`.

---

## STEP 3 — Edit Plan Contract

Document: [`docs/EDIT_PLAN_CONTRACT.md`](EDIT_PLAN_CONTRACT.md)  
Schema: `schema_version: "1.0"`  
On disk: `data/edit_agent/plans/<asset_id>/edit_plan.json`

---

## STEP 4–6 — Adapter

Module: [`scripts/nyc_auto/davinci_studio_adapter.py`](../scripts/nyc_auto/davinci_studio_adapter.py)

```
Autonomous Agent
    ↓
edit_plan.json
    ↓
DavinciStudioAdapter  (mode map + staging folder + CLI)
    ↓
run_davinci_folder_job.py   ← untouched Studio v1
```

- Strategy modes (`night_drive`, `manhattan_drive`, `highway_drive`, …) → `driving_music`  
- `ferry*` → `ferry_real`  
- `shorts*` → `shorts_cinematic`  
- Single-file sources staged as symlinks under  
  `/Volumes/SV_CACHE/davinci_studio/adapter_staging/<asset_id>/`  
- `audio` / `video` / `segments` fields reserved; **not** injected into Studio v1  

---

## STEP 7 — Dry-run result (2026-08-08)

Asset: `DJI_20260805163958_0083_D.MP4` (driving_value long queue #1, score 85.927)  
Plan: `data/edit_agent/plans/83725d49c65cf5d0/edit_plan.json`  
`content_class=night_manhattan` → Studio mode `driving_music`

```bash
/Users/ziweizhang/StateVerge/.venv/bin/python3 /Users/ziweizhang/StateVerge/scripts/davinci_studio/run_davinci_folder_job.py --input /Users/ziweizhang/StateVerge/data/edit_agent/adapter_staging/83725d49c65cf5d0 --mode driving_music --output-name nyc_night_manhattan_0083
```

No Resolve / MP4 render executed (`--dry-run-command` only).  
Studio v1 source tree left unmodified (modes untouched).

---

## Answers (checklist)

1. **Reusable Studio interfaces:** CLI `--input`, `--mode`, `--output-name`, `--dry-run`; modes `ferry_real` / `driving_music` / `shorts_cinematic`; output root `finished_for_youtube`; diagnose markers.  
2. **Agent still needs:** Strategy Brain that emits full `edit_plan` (content_class, decision why, metadata_context); QC gate; YouTube upload handoff from Studio output path; Analytics → Learning writeback (partially via edit_learning_agent).  
3. **edit_plan contract:** **Yes** — `docs/EDIT_PLAN_CONTRACT.md` + writer in adapter.  
4. **Adapter:** **Yes** — `scripts/nyc_auto/davinci_studio_adapter.py`.  
5. **Dry-run command:** printed by adapter `--dry-run-command` (recorded in integration dry-run run).
