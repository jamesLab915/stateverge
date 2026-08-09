# Human Actions Required

## Blocking for richer analytics (optional — closed loop already verified via Data API)

1. **Enable YouTube Analytics API** on GCP project `323149467590`:  
   https://console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=323149467590  
   Then re-auth with scope `https://www.googleapis.com/auth/yt-analytics.readonly` if requested.

## Optional production gates

2. **DaVinci full encode** — `export SV_AUTONOMOUS_RENDER=1`  
3. **Scheduled/public publish** — `export SV_AUTONOMOUS_PUBLISH=1` (only after privacy/QC gates)  
4. **Restart Control Center backend** once if `/nyc-autonomous` API 404  

## Not required right now

- OAuth for upload/readonly: **working** (token refresh OK)  
- Closed-loop private upload: **done** (see `data/autonomous/CLOSED_LOOP_EVIDENCE.json`)
