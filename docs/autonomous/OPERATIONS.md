# Operations

```bash
export PYTHONPATH=/Users/ziweizhang/StateVerge/src
./start_stateverge_autonomous.sh init
./start_stateverge_autonomous.sh once
./start_stateverge_autonomous.sh status
./start_stateverge_autonomous.sh loop 120   # forever
./start_stateverge_autonomous.sh stop
```

LaunchAgent (every 15 min one cycle):

```bash
cp scripts/launchd/com.stateverge.autonomous.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.stateverge.autonomous.plist
```

## Modes

| Mode | Behavior |
|------|----------|
| SAFE (default) | Analyze→plan→QC on source ref; no real DaVinci encode; upload off unless `SV_AUTONOMOUS_UPLOAD=1` |
| AUTO | Same + upload private when env/mode allows |
| FULL_AUTO | Set in `config/autonomous/autonomous_v1.json` + `SV_AUTONOMOUS_RENDER=1` for real Studio renders |

## Human blockers

See `HUMAN_ACTIONS_REQUIRED.md`.
