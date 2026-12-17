# STATEVERGE_SUPER_AGENT

> DON'T PREDICT AI. MINE THE CAPABILITY FRONTIER.
> The system does not chase AI news. It discovers what newly became possible, creates agents to explore those opportunities, tests them in the real world, and evolves from the results.

**ADDITIVE FIRST.** This package sits on top of existing StateVerge pipelines. It does not rewrite music label, Vanishing Trades, geo, YouTube analytics, LaunchAgents, or storage paths.

## Step 1 (current)

Empty lifeform boot:

```bash
# from repo root
.venv/bin/python3 -m stateverge_super_agent.core.super_agent
```

Writes `stateverge_super_agent/reports/SUPER_AGENT_HEALTH.md`.

Brain policy: `TASK → BRAIN_ROUTER → BEST_AVAILABLE_MODEL`.

HIGH_REASONING preferred (config): **cursor** (Cursor Agent SDK) → fallback claude → openai → local.  
Never hard-bound as `SUPER_AGENT = CURSOR`.

To enable Cursor as a live brain later:
1. Set `CURSOR_API_KEY` in env / `.env` (do not commit)
2. `pip install cursor-sdk` into `.venv`
3. Flip budget flags when ready (`ZERO_EXTERNAL_SPEND=false`, `EXPENSIVE_MODEL_CALLS_ENABLED=true`)
