"""Report backup verification evidence without touching the private destination folder."""
from __future__ import annotations

import json
import os
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT))
from stateverge_super_agent.core.evidence import check_backup

MOVE_LOG = Path.home() / 'StateVerge/logs/sv_backup_to_private_move.jsonl'
SNAPSHOTS = [
    Path('/Users/ziweizhang/Documents/Codex/2026-12-17/new-chat-4/outputs/SV_A_20261217_070605'),
    Path('/Users/ziweizhang/Documents/Codex/2026-12-17/new-chat-4/outputs/SV_A_20261217_070138'),
    Path('/Volumes/SV_BACKUP/SV_A_20261217_070605'),
]


def move_progress():
    if not MOVE_LOG.exists():
        return {'log': 'missing'}
    rows = [json.loads(line) for line in MOVE_LOG.read_text().splitlines() if line.strip()]
    counts = Counter(row.get('status') for row in rows)
    start = next((row for row in rows if row.get('status') == 'start'), {})
    moved = counts.get('moved', 0)
    failed = counts.get('failed', 0) + counts.get('error', 0)
    planned = start.get('planned_files')
    summary = next((row for row in reversed(rows) if row.get('status') == 'summary'), None)
    return {
        'log': str(MOVE_LOG),
        'mtime_local': time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(MOVE_LOG.stat().st_mtime)),
        'planned_files': planned,
        'moved': moved,
        'failed': failed,
        'remaining': None if planned is None else max(0, planned - moved - failed),
        'summary': {k: summary.get(k) for k in summary if k in ('status', 'moved', 'failed', 'planned_files', 'ok', 'errors')} if summary else None,
        'status_counts': dict(counts),
        'last_status': rows[-1].get('status') if rows else None,
        'last_ts': rows[-1].get('ts') if rows else None,
    }


def main():
    report = {
        'volumes': {name: Path('/Volumes', name).is_dir() for name in ('SV_BACKUP', 'Stateverge', 'SV_CACHE', 'SV_TRANSFER')},
        'nas_share': {
            'mounted': Path('/Volumes/Stateverge').is_dir(),
            'path': '/Volumes/Stateverge',
            'note': 'SMB share Stateverge; private destination exists as a top-level name only',
            'private_dest_name_present': Path('/Volumes/Stateverge/私人别碰').exists(),
        },
        'snapshots': [{'path': str(path), 'verified': check_backup(path)} for path in SNAPSHOTS],
        'move': move_progress(),
        'queue_evidence_loaded': False,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    os.umask(0o077)
    main()
