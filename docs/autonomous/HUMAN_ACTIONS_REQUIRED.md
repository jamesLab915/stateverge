# Human Actions Required

Only blocking items:

1. **YouTube OAuth** — if token invalid: run existing `scripts/nyc_auto/reauth_all_youtube.sh` or channel auth scripts.  
2. **Enable real render** — `export SV_AUTONOMOUS_RENDER=1` when ready for DaVinci encodes.  
3. **Enable upload** — `export SV_AUTONOMOUS_UPLOAD=1` or set mode AUTO/FULL_AUTO.  
4. **Drop Studio CSV** into `data/edit_agent/inbox/*.csv` until Analytics API is wired.  
5. **macOS Full Disk / Resolve permissions** — first-time OS prompts only.  

No other decisions required for SAFE autonomous cycles.
