# Geo Understand Layer — Status

**Branch:** `feature/geo-understand`  
**Pipeline:** `geo_understand_v1`

## Implementation

| Area | Status |
|------|--------|
| DB + asset ID reuse | PASS |
| Metadata / GPS read-only | PASS |
| Sidecar JSON | PASS |
| CLI / start script | PASS |
| OSM map manager (download on demand) | PASS (regions not yet downloaded) |
| Frame sampler + OCR normalize | PASS |
| Route continuity + confidence bands | PASS |
| Historical backfill resume | PASS |
| Dashboard + `/api/geo/*` | PASS |
| Autonomous `discover → geo_understand → analyze` | PASS (non-blocking) |
| Source never modified | PASS |

## Commands

```bash
./start_stateverge_autonomous.sh geo-health
./start_stateverge_autonomous.sh geo-status
./start_stateverge_autonomous.sh geo-scan --limit 10 --resume
./start_stateverge_autonomous.sh geo-backfill --resume --limit 50
./start_stateverge_autonomous.sh geo-asset <asset_id>
./start_stateverge_autonomous.sh geo-search "Williamsburg Bridge"
./start_stateverge_autonomous.sh geo-map list
./start_stateverge_autonomous.sh geo-map update --region new-york
python -m stateverge.geo …
```

## Known limitations

1. OSM `.osm.pbf` not installed yet — full graph map-matching deferred until `geo-map update`.
2. DJI clips often lack GPS + path place names → many UNKNOWN/UNCERTAIN (by design).
3. Tesseract OCR optional; quality varies; street OCR alone never CONFIRMED.
4. Continuous GPS track extraction (multi-point) not yet wired — single-point treated as weak evidence.
5. MAKE/SKIP not altered by geo scarcity (Phase policy: record only).
6. Full 100TB backfill is long-running; use `geo-backfill --resume`.
