#!/usr/bin/env bash
# 将 vanishing_trades/data 大文件迁移到外置卷（默认 SV_CACHE）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

pkill -f 'watch_fill_library|fill_library_to|main.py --build-library' 2>/dev/null || true
rm -f "$ROOT/logs/fill_library.pid" "$ROOT/logs/watch_fill_library.pid"
rm -rf "$ROOT/data/asset_library/.build.lockdir"

OLD_DATA="$ROOT/data"
NEW_DATA="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.data_dir)')"

if [[ "$OLD_DATA" == "$NEW_DATA" ]]; then
  echo "数据目录已是外置路径：$NEW_DATA"
  if [[ -d "$NEW_DATA/asset_library/videos" ]]; then
    echo "无需迁移。"
    exit 0
  fi
fi

echo "源：$OLD_DATA"
echo "目标：$NEW_DATA"
mkdir -p "$NEW_DATA"

MOVE_DIRS=(asset_library raw processed output deliverables samples queue review)
for d in "$MOVE_DIRS"; do
  if [[ -d "$OLD_DATA/$d" ]]; then
    echo "同步 $d …"
    rsync -a "$OLD_DATA/$d/" "$NEW_DATA/$d/"
  fi
done

# 更新素材库 CSV 中的 local_path
"$ROOT/.venv/bin/python" - <<'PY'
import csv
from pathlib import Path
from config import settings

csv_path = settings.asset_library_dir / "asset_library.csv"
if not csv_path.exists():
    print("无 asset_library.csv，跳过路径修正")
    raise SystemExit(0)

old_root = Path(__file__).resolve().parent.parent / "data"  # noqa: not used
# 旧路径前缀：项目内 data
repo_data = settings.root / "data"
new_root = settings.data_dir
rows = []
with csv_path.open(newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames or []
    for row in reader:
        lp = row.get("local_path", "")
        if lp.startswith(str(repo_data)):
            row["local_path"] = str(new_root / Path(lp).relative_to(repo_data))
        rows.append(row)

with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(rows)
print(f"已更新 CSV 路径 → {csv_path}")
PY

echo "删除系统盘旧数据（保留 trades/stories 等小文件）…"
for d in "$MOVE_DIRS"; do
  rm -rf "$OLD_DATA/$d"
done

echo "完成。当前数据目录："
"$ROOT/.venv/bin/python" main.py --library-stats
