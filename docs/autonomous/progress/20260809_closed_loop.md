# Closed Loop Verification — 2026-08-09

## Evidence file

`data/autonomous/CLOSED_LOOP_EVIDENCE.json`

## Round-trip

1. Historical backfill: 100 channel videos → REAL_YOUTUBE_DATA  
2. Private upload: `eed5057d85af7de2` → `UbBzFCsrEpI`  
3. Analytics collect (Data API) linked by youtube_video_id  
4. Learning run `learn_aa0873118726` → strategy `v1` → `v2`  
5. Next asset decision used `nyc_driving_heuristic_v2`  
6. Experiment `exp_1b781caaee` assigned + second private upload `CCYEBCW_QJw` → evaluated INCONCLUSIVE (single arm / zero views)

## Flags

CLOSED_LOOP_VERIFIED / YOUTUBE_FEEDBACK_LOOP_V1_READY / STATEVERGE_AUTONOMOUS_V1_READY = true  
AUTONOMOUS_LEVEL = 3  

## Verify command

`SV_AUTONOMOUS_UPLOAD=1 .venv/bin/python3 scripts/autonomous/verify_closed_loop.py`
