#!/usr/bin/env bash
# ./render-v5.sh <shot> <en|cn>
#   en -> prompts/v5/<shot>.txt     clips/<shot>.mp4
#   cn -> prompts/v5-cn/<shot>.txt  clips/<shot>-cn.mp4
set -euo pipefail
cd "$(dirname "$0")"
shot="${1:?shot}"; lang="${2:-en}"

case "$shot" in
  s1-alley)     imgs=(samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg samples/cab_v1_ref.jpg) ;;
  s2-door)      imgs=(samples/cab_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s3-backseat)  imgs=(samples/cab_int_v1_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s4-driving)   imgs=(samples/cab_int_v1_ref.jpg samples/sal_v3_ref.jpg) ;;
  s5-arrival)   imgs=(samples/building_v1_ref.jpg samples/cab_v1_ref.jpg) ;;
  s6-stoop)     imgs=(samples/building_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s7-door1b|s8-tea|s9-decline|s10-hallway|s11-goodbye)
                imgs=(samples/hall1_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  *) echo "unknown shot: $shot" >&2; exit 1 ;;
esac

case "$lang" in
  en) pdir="prompts/v5";    out="clips/$shot.mp4" ;;
  cn) pdir="prompts/v5-cn"; out="clips/$shot-cn.mp4" ;;
  *) echo "lang must be en|cn" >&2; exit 1 ;;
esac
[ -f "$pdir/$shot.txt" ] || { echo "no prompt $pdir/$shot.txt" >&2; exit 1; }

args=(); for i in "${imgs[@]}"; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "$pdir/$shot.txt" --duration 5 --resolution 720P --out "$out" \
  2>&1 | tee "logs/render-$shot-$lang.log"
