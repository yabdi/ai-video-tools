#!/usr/bin/env bash
# v3 re-shoots + two new ending beats. One command per shot, references in Image-N order.
set -euo pipefail
cd "$(dirname "$0")"
shot="${1:?s1-alley|s2-door|s7-door|s8-vestibule|s9-wave}"
out="${2:-clips/$shot.mp4}"
case "$shot" in
  s1-alley)     imgs=(samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg samples/cab_v1_ref.jpg) ;;
  s2-door)      imgs=(samples/cab_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s7-door)      imgs=(samples/hall_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s8-vestibule) imgs=(samples/vestibule_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s9-wave)      imgs=(samples/building_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  *) echo "unknown shot: $shot" >&2; exit 1 ;;
esac
args=(); for i in "${imgs[@]}"; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "prompts/v3/$shot.txt" --duration 5 --resolution 720P --out "$out" \
  2>&1 | tee "logs/render-$shot.log"
