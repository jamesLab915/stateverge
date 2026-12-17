#!/bin/bash
set -e
cd /Users/ziweizhang/StateVerge

NAMES=("yellow_turban" "cao_cao" "liu_bei_cottage" "sun_quan_jiangdong" "red_cliffs" "closing_scroll")
PROMPTS=(
  "ancient chinese peasant rebellion, yellow headbands, torches at night, burning village in background, han dynasty era, chaotic crowd with makeshift weapons, dramatic smoke, cinematic, highly detailed"
  "stern chinese warlord general in ornate black armor, standing in a war tent lit by candlelight, map scrolls on table, han dynasty era, cinematic lighting, highly detailed, dramatic"
  "misty mountain thatched cottage, ancient chinese scholar's hermitage, snow falling, a nobleman in robes waiting respectfully outside the door, tranquil atmosphere, traditional chinese ink painting style, cinematic"
  "yangtze river at dusk, ancient chinese naval fleet with sails, southern china landscape, mountains in mist, warm golden light, cinematic wide shot, highly detailed"
  "epic naval battle at night, ancient chinese warships engulfed in flames on a river, reflections of fire on water, dramatic smoke and embers, cinematic, highly detailed"
  "close up of an ancient chinese calligraphy scroll and ink brush on a wooden desk, candlelight, soft shadows, contemplative mood, traditional chinese aesthetic, cinematic still life"
)

for i in "${!NAMES[@]}"; do
  echo "=== ${NAMES[$i]} ==="
  python3 scripts/comfyui_gen/generate_scene_image.py \
    --prompt "${PROMPTS[$i]}" \
    --out "topics/sanguo_yanyi_intro_cn/assets/generated/${NAMES[$i]}.png" \
    --width 1344 --height 768 --seed $((100 + i))
done

ls -la topics/sanguo_yanyi_intro_cn/assets/generated/
