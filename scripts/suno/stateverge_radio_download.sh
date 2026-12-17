#!/bin/zsh
# StateVerge Radio — 交互式前台下载（输入数量）
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"

ALBUMS=(
  "fiona_sv_light_ahead:0:Fiona-SV · Light Ahead"
  "fiona_sv_grace_carries_you:20:Fiona-SV · Grace Carries You"
  "james_sv_still_waters:40:James-SV · Still Waters"
  "james_sv_city_lights:60:James-SV · City Lights"
  "james_sv_grace_carries_you:80:James-SV · Grace Carries You"
)

count_existing() {
  local dir="$1"
  find "$dir" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' '
}

echo ""
echo "══════════════════════════════════════════════════════"
echo "  StateVerge Radio · 下载（前台页面）"
echo "══════════════════════════════════════════════════════"
echo "根目录: $ROOT"
echo ""
echo "当前进度:"
for row in "${ALBUMS[@]}"; do
  cat="${row%%:*}"
  rest="${row#*:}"
  skip="${rest%%:*}"
  label="${rest#*:}"
  mkdir -p "$ROOT/$cat"
  n=$(count_existing "$ROOT/$cat")
  echo "  $label  ${n} 首  (workspace skip=$skip)"
done
echo ""
echo "  1. Fiona · Light Ahead"
echo "  2. Fiona · Grace Carries You"
echo "  3. James · Still Waters"
echo "  4. James · City Lights"
echo "  5. James · Grace Carries You"
echo "  6. 全部专辑（按 workspace 顺序）"
echo ""
read -r "choice?选择 [1-6]: "
read -r "target?下载到每张/该专辑共几首（目标总数）: "

if [[ ! "$target" =~ ^[0-9]+$ ]] || [[ "$target" -le 0 ]]; then
  echo "❌ 请输入正整数"
  exit 1
fi

echo ""
echo "⚠️  保持 Chromium 在前台，Suno /create → Workspace 可见"
read -r "?按 Enter 开始下载 … "

if [[ "$choice" == "6" ]]; then
  PLAN=""
  for row in "${ALBUMS[@]}"; do
    cat="${row%%:*}"
    rest="${row#*:}"
    skip="${rest%%:*}"
    mkdir -p "$ROOT/$cat"
    have=$(count_existing "$ROOT/$cat")
    need=$(( target - have ))
    if [[ "$need" -le 0 ]]; then
      continue
    fi
    if [[ -n "$PLAN" ]]; then PLAN+=","; fi
    PLAN+="${cat}:${need}:${skip}"
  done
  if [[ -z "$PLAN" ]]; then
    echo "✅ 全部专辑已达目标 ${target} 首"
    exit 0
  fi
  python3 suno_download_pending.py --library-root "$ROOT" --plan "$PLAN"
else
  if [[ ! "$choice" =~ ^[1-5]$ ]]; then
    echo "❌ 无效选择"
    exit 1
  fi
  row="${ALBUMS[$((choice - 1))]}"
  cat="${row%%:*}"
  rest="${row#*:}"
  skip="${rest%%:*}"
  mkdir -p "$ROOT/$cat"
  have=$(count_existing "$ROOT/$cat")
  need=$(( target - have ))
  if [[ "$need" -le 0 ]]; then
    echo "✅ $cat 已有 ${have} 首，已达目标 ${target}"
    exit 0
  fi
  python3 suno_download_pending.py \
    --category "$cat" \
    --library-root "$ROOT" \
    --count "$need" \
    --skip "$skip"
fi

echo ""
echo "下载后进度:"
for row in "${ALBUMS[@]}"; do
  cat="${row%%:*}"
  n=$(count_existing "$ROOT/$cat")
  echo "  $cat: ${n} 首"
done
