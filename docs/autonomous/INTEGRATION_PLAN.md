# Integration Plan (executing now)

1. ✅ Audit docs  
2. SQLite asset state + transitions  
3. Strategy memory (versioned)  
4. StrategyBrain (reuse queues + strategy memory)  
5. Orchestrator `python -m stateverge.autonomous`  
6. Workers: discover→…→learn wrapping existing CLIs  
7. QC gate + private upload worker  
8. Analytics CSV → learn → strategy bump  
9. `start_stateverge_autonomous.sh` + launchd  
10. Integration dry-run (no huge 4K render)  
11. system_status.json from real checks  
12. Continue until max autonomy without human blockers  

**Cold start:** heuristic strategy until ≥N outcomes; mark confidence low.  
**Render:** default SAFE uses adapter `--dry-run-command` unless `SV_AUTONOMOUS_RENDER=1`.  
**Upload:** private only unless mode FULL_AUTO + permissions.  
