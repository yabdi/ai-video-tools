#!/usr/bin/env bash
# Render one 5 s shot with the right references, in the right Image-N order.
#
#   aiv-render s8-tea en          -> clips/s8-tea.mp4     (prompts/en/s8-tea.txt)
#   aiv-render s8-tea cn          -> clips/s8-tea-cn.mp4  (prompts/cn/s8-tea.txt)
#   aiv-render s8-tea ko          -> clips/s8-tea-ko.mp4  (prompts/ko/s8-tea.txt)
#   aiv-render s8-tea en clips/s8-tea-v2.mp4              (custom output path)
#
# Wordless beats have no prompts/cn or prompts/ko file and fall back to the English
# prompt, which is exactly how the Mandarin and Korean cuts share them.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

shot="${1:?shot name, e.g. s8-tea (or --check)}"
lang="${2:-en}"

# --check: print the resolved prompt, references and output for every shot, no calls
if [ "$shot" = "--check" ]; then
  for s in s1-alley s2-door s3-backseat s4-driving s5-arrival s6-stoop \
           s7-door1b s8-tea s9-decline s10-hallway s11-goodbye s12-close; do
    for l in en cn ko; do
      p="prompts/$l/$s.txt"; o="clips/$s.mp4"
      [ "$l" = cn ] && o="clips/$s-cn.mp4"; [ "$l" = ko ] && o="clips/$s-ko.mp4"
      shared=""; [ ! -f "$p" ] && { p="prompts/en/$s.txt"; shared=" (shared EN)"; }
      printf "%-8s %-12s %-46s -> %s%s\n" "$l" "$s" "$p" "$o" "$shared"
    done
  done
  exit 0
fi

case "$shot" in
  s1-alley)     imgs=(samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg samples/cab_v1_ref.jpg) ;;
  s2-door)      imgs=(samples/cab_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s3-backseat)  imgs=(samples/cab_int_v1_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s4-driving)   imgs=(samples/cab_int_v1_ref.jpg samples/sal_v3_ref.jpg) ;;
  s5-arrival)   imgs=(samples/building_v1_ref.jpg samples/cab_v1_ref.jpg) ;;
  s6-stoop)     imgs=(samples/building_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
  s7-door1b|s8-tea|s9-decline|s10-hallway|s11-goodbye|s12-close)
                imgs=(samples/hall1_v1_ref.jpg samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg) ;;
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
