#!/usr/bin/env python3
"""One-glance status for YouTube music research orchestrator + all music channels."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.trend_drive.music_research_orchestrator import check_channel_readiness, list_music_channels  # noqa: E402
from agents.trend_drive.paths import trend_drive_paths  # noqa: E402


def main() -> int:
    paths = trend_drive_paths()
    research = paths["research"] / "latest_research.json"
    orch = paths["research"] / "latest_orchestrator_run.json"

    print("StateVerge Ops — Music Research Orchestrator")
    print(f"  SV_BACKUP mounted: {paths['root'].is_dir()}")
    if research.is_file():
        rep = json.loads(research.read_text(encoding="utf-8"))
        print(f"  research: {rep.get('report_id')} @ {rep.get('generated_at', '')[:19]}")
    else:
        print("  research: MISSING — run research-orchestrate")
    if orch.is_file():
        run = json.loads(orch.read_text(encoding="utf-8"))
        print(f"  last orchestrator: {run.get('started_at', '')[:19]} status={run.get('status')}")
    print("")
    for ch_id in list_music_channels():
        snap = check_channel_readiness(ch_id)
        blocked = ", ".join(snap.get("blocked") or []) or "ok"
        print(
            f"  [{ch_id}] audio={snap.get('audio_count')} renders={snap.get('render_count')} "
            f"brief={'yes' if snap.get('brief_ready') else 'no'} | {blocked}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
