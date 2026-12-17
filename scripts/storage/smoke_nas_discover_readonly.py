#!/usr/bin/env python3
"""Read-only NAS discover smoke test. Does not analyze, import, or modify media."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from utils.storage_roots import (  # noqa: E402
    identity_path,
    raw_inbox_dirs,
    resolve_media_path,
    summarize_roots,
)
from stateverge.autonomous.media_probe import asset_id_for  # noqa: E402


def _count_videos(root: Path, limit: int = 5000) -> list[Path]:
    out: list[Path] = []
    if not root.is_dir():
        return out
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if p.name.startswith(".") or p.suffix.lower() not in {".mp4", ".mov", ".m4v"}:
            continue
        out.append(p)
        if len(out) >= limit:
            break
    return out


def main() -> int:
    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "read_only_smoke",
        "roots": summarize_roots(),
        "mapping": {
            "/Volumes/SV_CACHE": "/Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2",
            "/Volumes/SV_BACKUP": "/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_1",
            "/Volumes/SV_TRANSFER": "/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_2",
        },
        "inbox": [str(p) for p in raw_inbox_dirs()],
        "inbox_online": {str(p): p.is_dir() for p in raw_inbox_dirs()},
    }
    auto_db = ROOT / "data" / "autonomous" / "stateverge_autonomous.db"
    geo_db = ROOT / "data" / "geo" / "db" / "geo_index.sqlite"
    editor_db = ROOT / "data" / "editor_v2" / "db" / "editor_v2.sqlite"
    sidecar_dir = ROOT / "data" / "geo" / "sidecars"
    artifacts = ROOT / "artifacts" / "editor_v2"

    auto_by_id: dict[str, dict] = {}
    auto_dup_ids = 0
    auto_prefixes: Counter[str] = Counter()
    if auto_db.is_file():
        con = sqlite3.connect(str(auto_db))
        con.row_factory = sqlite3.Row
        for r in con.execute("SELECT asset_id, path, status FROM assets"):
            aid = r["asset_id"]
            if aid in auto_by_id:
                auto_dup_ids += 1
            auto_by_id[aid] = dict(r)
            p = r["path"] or ""
            if p.startswith("/Volumes/SV_CACHE"):
                auto_prefixes["SV_CACHE"] += 1
            elif p.startswith("/Volumes/SV_BACKUP"):
                auto_prefixes["SV_BACKUP"] += 1
            elif p.startswith("/Volumes/SV_TRANSFER"):
                auto_prefixes["SV_TRANSFER"] += 1
            else:
                auto_prefixes["OTHER"] += 1
        con.close()

    geo_by_id: dict[str, str] = {}
    if geo_db.is_file():
        con = sqlite3.connect(str(geo_db))
        con.row_factory = sqlite3.Row
        try:
            for r in con.execute("SELECT asset_id, source_path FROM assets"):
                geo_by_id[r["asset_id"]] = r["source_path"]
        except sqlite3.Error:
            pass
        con.close()

    editor_ids: set[str] = set()
    if editor_db.is_file():
        con = sqlite3.connect(str(editor_db))
        try:
            for (aid,) in con.execute("SELECT DISTINCT asset_id FROM scene_dna"):
                editor_ids.add(aid)
        except sqlite3.Error:
            pass
        con.close()

    sampled = 0
    associated = 0
    missing_nas = 0
    missing_identity = 0
    id_mismatch = 0
    broken_geo = 0
    samples: list[dict] = []
    seen_ids: Counter[str] = Counter()

    for inbox in raw_inbox_dirs():
        videos = _count_videos(inbox, limit=800)
        report.setdefault("videos_sampled_per_inbox", {})[str(inbox)] = len(videos)
        for nas_path in videos:
            sampled += 1
            ident = identity_path(nas_path)
            physical = resolve_media_path(ident)
            if not physical.is_file():
                missing_nas += 1
            if not ident.exists() and not physical.is_file():
                missing_identity += 1
            aid = asset_id_for(nas_path)
            aid2 = asset_id_for(ident)
            if aid != aid2:
                id_mismatch += 1
            seen_ids[aid] += 1
            row = auto_by_id.get(aid)
            sidecar = sidecar_dir / f"{aid}.geo.json"
            art = artifacts / aid
            if row:
                associated += 1
            geo_src = geo_by_id.get(aid)
            if geo_src and not resolve_media_path(geo_src).is_file() and not Path(geo_src).is_file():
                broken_geo += 1
            if len(samples) < 12:
                samples.append(
                    {
                        "nas_path": str(nas_path),
                        "identity_path": str(ident),
                        "physical_read": str(physical),
                        "asset_id": aid,
                        "autonomous_status": (row or {}).get("status"),
                        "geo_sidecar": sidecar.is_file(),
                        "editor_artifacts": art.is_dir(),
                        "in_editor_dna": aid in editor_ids,
                    }
                )

    report.update(
        {
            "autonomous_assets": len(auto_by_id),
            "autonomous_path_prefixes": dict(auto_prefixes),
            "duplicate_asset_ids_in_db": auto_dup_ids,
            "geo_assets": len(geo_by_id),
            "editor_dna_assets": len(editor_ids),
            "nas_videos_sampled": sampled,
            "matched_existing_autonomous_id": associated,
            "unmatched_new_ids": sampled - associated,
            "missing_nas_file": missing_nas,
            "id_mismatch_identity_vs_nas": id_mismatch,
            "broken_geo_source_after_resolve": broken_geo,
            "duplicate_ids_in_nas_sample": sum(1 for _, c in seen_ids.items() if c > 1),
            "samples": samples,
            "affected_modules": [
                "config/storage_roots.env",
                "src/utils/storage_roots.py",
                "src/stateverge/autonomous/media_probe.py (asset_id_for)",
                "src/stateverge/autonomous/workers.py (discover/read)",
                "src/stateverge/autonomous/db.py (no duplicate asset_id import)",
                "src/stateverge/geo/scan.py",
                "src/stateverge/editor/cli.py",
                "src/utils/footage_paths.py",
                "config/autonomous/autonomous_v1.json",
                "config/nyc_long_daily_v1.json",
                "config/storage_map.env",
                "config/driving_value_engine_v1.json",
                "src/stateverge/autonomous/health.py",
            ],
            "not_switched_yet": [
                "WORK_ROOT jobs/renders/logs still SV_CACHE",
                "OUTPUT_ROOT publish_pack/ready_to_upload still SV_TRANSFER",
                "music_root / deliverables_dir still SV_CACHE until OUTPUT cutover",
                "hundreds of scripts with hardcoded /Volumes/SV_* (see grep inventory)",
            ],
            "ssd_cleanup": "NOT_APPROVED",
            "git": "no commit/push",
        }
    )
    out = ROOT / "migration_work" / "STORAGE_PATH_CUTOVER_AUDIT.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    md = ROOT / "migration_work" / "STORAGE_PATH_CUTOVER_AUDIT.md"
    md.write_text(
        f"""# Storage path cutover audit (read-only)

Generated: {report['generated_at']}

## Roots
```
STORAGE_ROOT={report['roots'].get('STORAGE_ROOT')}
RAW_ROOT={report['roots'].get('RAW_ROOT')}
WORK_ROOT={report['roots'].get('WORK_ROOT')}
OUTPUT_ROOT={report['roots'].get('OUTPUT_ROOT')}
```

## Old → new mapping
| Identity (asset_id) | Physical read (NAS) |
|---|---|
| `/Volumes/SV_CACHE` | `/Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2` |
| `/Volumes/SV_BACKUP` | `/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_1` |
| `/Volumes/SV_TRANSFER` | `/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_2` |

## Discover smoke
- NAS videos sampled: {sampled}
- Matched existing autonomous asset_id: {associated}
- Unmatched (would be new if imported): {sampled - associated}
- Missing NAS file: {missing_nas}
- asset_id mismatch identity vs NAS path: {id_mismatch}
- Duplicate IDs in DB: {auto_dup_ids}
- Duplicate IDs in NAS sample: {report['duplicate_ids_in_nas_sample']}
- Broken geo source after resolve: {broken_geo}

Autonomous DB still stores identity paths (`SV_CACHE`={auto_prefixes.get('SV_CACHE',0)}, `SV_BACKUP`={auto_prefixes.get('SV_BACKUP',0)}). Reads resolve to NAS.

## SSD cleanup
**Not approved.** Source SSDs remain intact. No commit/push.
""",
        encoding="utf-8",
    )
    print(json.dumps({k: report[k] for k in (
        "nas_videos_sampled", "matched_existing_autonomous_id", "unmatched_new_ids",
        "missing_nas_file", "id_mismatch_identity_vs_nas", "duplicate_asset_ids_in_db",
        "broken_geo_source_after_resolve",
    )}, indent=2))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
