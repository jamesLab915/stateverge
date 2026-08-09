# Executive Summary — Closed Loop

## Verified (REAL evidence)

See `data/autonomous/CLOSED_LOOP_EVIDENCE.json`.

| Field | Value |
|-------|-------|
| Asset | `eed5057d85af7de2` |
| YouTube | `UbBzFCsrEpI` (private) |
| Render | `5d0908b7cd80a197` |
| Analytics rows | 203+ |
| Learning run | `learn_aa0873118726` |
| Strategy | `nyc_driving_heuristic_v1` → `v2` |
| Next decision | used `nyc_driving_heuristic_v2` |

Flags (evidence-gated):

- `CLOSED_LOOP_VERIFIED=true`
- `YOUTUBE_FEEDBACK_LOOP_V1_READY=true`
- `LEARNING_ENGINE_V1_READY=true`
- `STATEVERGE_AUTONOMOUS_V1_READY=true`
- **AUTONOMOUS_LEVEL=3** (analytics+learning). Level 5 requires FULL_AUTO + publish/render envs.

## What runs automatically

`./start_stateverge_autonomous.sh once|loop` with rate limits (1 render / 1 upload per cycle).  
`SV_AUTONOMOUS_UPLOAD=1` enables private upload. Publisher OAuth failure → `NEEDS_ACCOUNT_REAUTH` (system stays ONLINE).

## Data honesty

- Production learning: **REAL_YOUTUBE_DATA** (Data API stats + channel backfill)
- CTR / retention / watch time: **UNAVAILABLE** until Analytics API enabled on GCP
- SAFE FFmpeg preview scores ≠ YouTube performance

## Human only

Enable YouTube Analytics API (optional) for CTR/retention. See `HUMAN_ACTIONS_REQUIRED.md`.
