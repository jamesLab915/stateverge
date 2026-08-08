# Executive Summary — StateVerge Autonomous OS

## What works automatically now (SAFE)

Drop / keep DJI raw under configured inbox → LaunchAgent / `./start_stateverge_autonomous.sh once` runs:

1. Discover (immutable path refs)  
2. Analyze (ffprobe + understanding with confidence)  
3. Strategy Brain MAKE/SKIP (+ optional experiment arm)  
4. Edit plan → DaVinci Folder Studio **command** (modes unchanged)  
5. SAFE render = source reference (real encode only if `SV_AUTONOMOUS_RENDER=1`)  
6. QC → metadata (title families, chapters skeleton)  
7. Upload skipped unless `SV_AUTONOMOUS_UPLOAD=1` / AUTO  
8. Learn from Studio CSV outcomes → observations / strategy bump when n≥8  

Operator view: Control Center **NYC Auto OS** (`/nyc-autonomous`) or `data/autonomous/dashboard.html`.

## Cannot auto yet (external / safety)

- YouTube OAuth if token invalid  
- Real DaVinci encode / private upload (env gates)  
- Live Analytics API (CSV drop works)  
- `STATEVERGE_AUTONOMOUS_V1_READY` stays **false** until upload lineage exists  

## Agent learned recently

Cold start: outcomes file present but sample size still below Level-3 strategy update threshold. Cohort normalization + experiment templates are live; no production myth rules applied.

## Autonomous level

**SAFE closed-loop skeleton + Layer 2** (understanding / experiments / dashboard / policy catalog).

Verified cycle evidence in `data/autonomous/system_status.json` and `docs/autonomous/progress/`.

Entry: `./start_stateverge_autonomous.sh once|status|health|loop`  
Docs: `docs/autonomous/`  
LaunchAgent: `com.stateverge.autonomous` (15 min)
