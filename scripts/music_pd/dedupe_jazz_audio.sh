#!/bin/bash
# Keep one MP3 per jazz song (version_1 only), renumber jazz_001..N
set -euo pipefail

JAZZ_DIR="${JAZZ_DIR:-/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic/jazz}"
QUarantine="${JAZZ_DIR}/_version2_removed"
CATALOG="${CATALOG:-/Users/ziweizhang/StateVerge/scripts/suno/stateverge_public_domain_classic_catalog.json}"

[ -d "$JAZZ_DIR" ] || { echo "Missing: $JAZZ_DIR"; exit 1; }
mkdir -p "$QUarantine"

python3 - <<'PY' "$CATALOG" "$JAZZ_DIR" "$QUarantine"
import json, shutil, sys
from pathlib import Path

catalog_path, jazz_dir, quarantine = map(Path, sys.argv[1:4])
cat = json.loads(catalog_path.read_text())
jazz = next(a for a in cat if a.get("folder") == "jazz")
variants = jazz["prompt_variants"]

files = sorted(
    p for p in jazz_dir.glob("jazz_*.mp3")
    if p.is_file() and not p.name.startswith("._")
)
if not files:
    print("No jazz_*.mp3 files found")
    sys.exit(0)

# Old layout: first 12 songs had v1+v2 interleaved → drop even slots 2,4,...,24
legacy_v2 = {f"jazz_{i:03d}.mp3" for i in range(2, 25, 2)}
keep: list[Path] = []
for f in files:
    if f.name in legacy_v2:
        shutil.move(str(f), str(quarantine / f.name))
        print(f"quarantine {f.name}")
    else:
        keep.append(f)

# Renumber to match new catalog order (one file per variant)
tmp = jazz_dir / "_renumber_tmp"
tmp.mkdir(exist_ok=True)
for idx, src in enumerate(keep, start=1):
    dst = tmp / f"jazz_{idx:03d}.mp3"
    shutil.move(str(src), str(dst))

for dst in sorted(tmp.glob("jazz_*.mp3")):
    shutil.move(str(dst), str(jazz_dir / dst.name))
tmp.rmdir()

final = sorted(jazz_dir.glob("jazz_*.mp3"))
print(f"kept {len(final)} files (catalog target {len(variants)})")
if len(final) != len(variants):
    print("WARN: file count != catalog variants; run Suno for missing tracks")
PY

echo "Done. Removed v2 copies → $QUarantine"
