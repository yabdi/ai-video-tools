#!/usr/bin/env bash
# Render one 5 s shot of movement IV, "The Book", with the right references in the
# right Image-N order.
#
#   aiv-render s5-hug en          -> clips/s5-hug.mp4    (prompts/en/s5-hug.txt)
#   aiv-render s5-hug ko          -> clips/s5-hug-ko.mp4 (prompts/ko/s5-hug.txt)
#   aiv-render --check            # print the mapping, no calls
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

shot="${1:?shot name, e.g. s5-hug (or --check)}"
lang="${2:-en}"

if [ "$shot" = "--check" ]; then
  for s in s1-clock s2-go s3-ask s4-why s5-gift s6-hug s7-smile; do
    for l in en cn ko; do
      p="prompts/$l/$s.txt"; o="clips/$s.mp4"
      [ "$l" = cn ] && o="clips/$s-cn.mp4"; [ "$l" = ko ] && o="clips/$s-ko.mp4"
      shared=""; [ ! -f "$p" ] && { p="prompts/en/$s.txt"; shared=" (shared EN)"; }
      printf "%-4s %-10s %-34s -> %s%s\n" "$l" "$s" "$p" "$o" "$shared"
    done
  done
  exit 0
fi

# Image order: the table first (geometry + props), then the people.
case "$shot" in
  s1-clock)      imgs=(samples/table_canon_v2_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s2-go|s3-ask|s4-why|s5-gift|s6-hug)
                 imgs=(samples/table_canon_v2_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s7-smile)      imgs=(samples/room_clean_v1_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  *) echo "unknown shot: $shot" >&2; exit 1 ;;
esac

case "$lang" in
  en) prompt="prompts/en/$shot.txt"; out="${3:-clips/$shot.mp4}" ;;
  cn) prompt="prompts/cn/$shot.txt"; out="${3:-clips/$shot-cn.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;
  ko) prompt="prompts/ko/$shot.txt"; out="${3:-clips/$shot-ko.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;
  *) echo "lang must be en|cn|ko" >&2; exit 1 ;;
esac
[ -f "$prompt" ] || { echo "no prompt $prompt" >&2; exit 1; }

mkdir -p clips logs
args=(); for i in "${imgs[@]}"; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "$prompt" --duration 5 --resolution 720P --out "$out" \
  2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
