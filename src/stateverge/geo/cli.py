"""CLI: python -m stateverge.geo ..."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from stateverge.autonomous.config import repo_root
from stateverge.geo.db import GeoDB
from stateverge.geo.map_manager import MapManager
from stateverge.geo.scan import health, run_scan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge Geo Understand")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("health", help="Geo health")
    sub.add_parser("status", help="Geo status / counts")

    p_scan = sub.add_parser("scan", help="Scan assets")
    p_scan.add_argument("--all", action="store_true")
    p_scan.add_argument("--asset-id", default=None)
    p_scan.add_argument("--path", type=Path, default=None)
    p_scan.add_argument("--resume", action="store_true", default=True)
    p_scan.add_argument("--no-resume", action="store_true")
    p_scan.add_argument("--limit", type=int, default=10)
    p_scan.add_argument("--force", action="store_true")
    p_scan.add_argument("--dry-run", action="store_true")
    p_scan.add_argument("--no-ocr", action="store_true")
    p_scan.add_argument("--no-sample", action="store_true")

    p_bf = sub.add_parser("backfill", help="Historical backfill")
    p_bf.add_argument("--resume", action="store_true", default=True)
    p_bf.add_argument("--no-resume", action="store_true")
    p_bf.add_argument("--limit", type=int, default=50)
    p_bf.add_argument("--force", action="store_true")

    p_asset = sub.add_parser("asset", help="Show asset geo")
    p_asset.add_argument("asset_id")

    p_search = sub.add_parser("search", help="Search geo index")
    p_search.add_argument("query")
    p_search.add_argument("--min-confidence", type=float, default=0.45)
    p_search.add_argument("--limit", type=int, default=20)

    p_map = sub.add_parser("map", help="OSM map manager")
    p_map.add_argument("action", choices=("list", "ensure", "update", "verify"))
    p_map.add_argument("--region", default=None)

    args = ap.parse_args(argv)
    db_path = repo_root() / "data" / "geo" / "db" / "geo_index.sqlite"

    if args.cmd in ("health", "status"):
        print(json.dumps(health(), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "scan":
        resume = not args.no_resume
        out = run_scan(
            all_assets=bool(args.all),
            asset_id=args.asset_id,
            path=args.path,
            resume=resume,
            limit=None if args.all else args.limit,
            force=bool(args.force),
            dry_run=bool(args.dry_run),
            enable_ocr=not args.no_ocr,
            sample=not args.no_sample,
        )
        print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
        return 0 if out.get("failed", 0) == 0 or out.get("processed", 0) > 0 else 1

    if args.cmd == "backfill":
        resume = not getattr(args, "no_resume", False)
        out = run_scan(
            all_assets=True,
            resume=resume,
            limit=args.limit,
            force=bool(args.force),
            enable_ocr=True,
            sample=True,
        )
        print(json.dumps({k: out.get(k) for k in ("run_id", "processed", "skipped", "failed", "unknown", "counts")}, indent=2))
        return 0

    if args.cmd == "asset":
        db = GeoDB(db_path)
        row = db.get_asset(args.asset_id)
        if not row:
            print(json.dumps({"ok": False, "error": "not_found"}))
            return 1
        side = row.get("sidecar_path")
        payload = {"ok": True, "asset": row}
        if side and Path(str(side)).is_file():
            payload["sidecar"] = json.loads(Path(str(side)).read_text(encoding="utf-8"))
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return 0

    if args.cmd == "search":
        db = GeoDB(db_path)
        q = args.query
        # naive parse: "Williamsburg Bridge" / "Brooklyn" / "I-278"
        rows = db.search(tag=q, landmark=q, road=q, bridge=q, borough=q, min_confidence=args.min_confidence, limit=args.limit)
        if not rows:
            rows = db.search(tag=q, min_confidence=args.min_confidence, limit=args.limit)
        print(json.dumps({"ok": True, "query": q, "count": len(rows), "results": rows}, indent=2, default=str))
        return 0

    if args.cmd == "map":
        mm = MapManager()
        if args.action == "list":
            print(json.dumps(mm.list_regions(), indent=2))
            return 0
        if not args.region:
            print(json.dumps({"ok": False, "error": "--region required"}))
            return 2
        if args.action == "ensure":
            print(json.dumps(mm.ensure_region(args.region, download=False), indent=2))
        elif args.action == "update":
            print(json.dumps(mm.update_region(args.region), indent=2))
        elif args.action == "verify":
            print(json.dumps(mm.verify_region(args.region), indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
