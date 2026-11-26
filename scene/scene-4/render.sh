#!/usr/bin/env bash
# Render one 5 s shot of "Most Mornings" with the right references, in the right
# Image-N order.
#
#   aiv-render s8-ask en          -> clips/s8-ask.mp4     (prompts/en/s8-ask.txt)
#   aiv-render s8-ask cn          -> clips/s8-ask-cn.mp4  (prompts/cn/s8-ask.txt)
#   aiv-render s8-ask ko          -> clips/s8-ask-ko.mp4  (prompts/ko/s8-ask.txt)
#   aiv-render s8-ask en clips/s8-ask-v2.mp4              (custom output path)
#
# Wordless beats (s1-diner s2-page s3-enter s5-lid s6-sees) have no prompts/cn or
# prompts/ko file and fall back to the English prompt, which is how the Mandarin and
# Korean cuts share them.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

shot="${1:?shot name, e.g. s8-ask (or --check)}"
lang="${2:-en}"

# --check: print the resolved prompt, references and output for every shot, no calls
if [ "$shot" = "--check" ]; then
  for s in s1-diner s2-page s3-enter s4-order s5-lid s6-sees \
           s7-cross s8-ask s9-sit s10-names s11-thanks s12-talk; do
    for l in en cn ko; do
      p="prompts/$l/$s.txt"; o="clips/$s.mp4"
      [ "$l" = cn ] && o="clips/$s-cn.mp4"; [ "$l" = ko ] && o="clips/$s-ko.mp4"
      shared=""; [ ! -f "$p" ] && { p="prompts/en/$s.txt"; shared=" (shared EN)"; }
      printf "%-8s %-12s %-46s -> %s%s\n" "$l" "$s" "$p" "$o" "$shared"
    done
  done
  exit 0
fi

# Image order: the room first (geography), then the people in the order they matter.
# v6 geometry: ONE canon table (room_v3 wide / table_canon_v2 tight), counter_v1 for
# the ordering beats. The plates carry the props so no shot has to invent a book.
case "$shot" in
  s1-diner)     imgs=(samples/room_v3_ref.jpg   samples/sal_morning_v1_ref.jpg) ;;
  s2-page)      imgs=(samples/table_clean_v1_ref.jpg samples/sal_morning_v1_ref.jpg) ;;
  s3-enter)     imgs=(samples/room_v3_ref.jpg   samples/woman_morning_v1_ref.jpg samples/sal_morning_v1_ref.jpg) ;;
  s4-order)     imgs=(samples/counter_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s5-lid)       imgs=(samples/counter_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s6-sees)      imgs=(samples/table_clean_v1_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s7-cross)     imgs=(samples/table_canon_v2_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  s8-ask|s9-sit|s10-names|s11-thanks|s12-talk)
                imgs=(samples/table_canon_v2_ref.jpg samples/sal_morning_v1_ref.jpg samples/woman_morning_v1_ref.jpg) ;;
  *) echo "unknown shot: $shot" >&2; exit 1 ;;
esac

case "$lang" in
  en) prompt="prompts/en/$shot.txt"; out="${3:-clips/$shot.mp4}" ;;
  cn) prompt="prompts/cn/$shot.txt"; out="${3:-clips/$shot-cn.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;   # wordless beat: shared
  ko) prompt="prompts/ko/$shot.txt"; out="${3:-clips/$shot-ko.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;   # wordless beat: shared
  *) echo "lang must be en|cn|ko" >&2; exit 1 ;;
esac
[ -f "$prompt" ] || { echo "no prompt $prompt" >&2; exit 1; }

mkdir -p clips logs
args=(); for i in "${imgs[@]}"; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "$prompt" --duration 5 --resolution 720P --out "$out" \
  2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
