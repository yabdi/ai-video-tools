#!/usr/bin/env bash
# Render one voiced scene-2 take in the Korean cut, with the right references in the
# right Image-N order.
#
#   aiv-render s3-struggle ko        -> clips/s3-struggle-ko.mp4   (4 s, 16:9)
#   aiv-render s6-shout ko           -> clips/s6-shout-ko.mp4      (5 s, 16:9)
#   aiv-render hug ko                -> clips/seg6-hug-ko.mp4      (5 s, 16:9)
#   aiv-render voice-woman ko        -> voice-woman-ko.mp4         (5 s, 9:16)
#   aiv-render hug ko clips/hug-ko-v2.mp4                          (custom output)
#   aiv-render --check               list the mapping, no calls
#
# The English and Mandarin takes of these beats already exist; this script exists so
# the Korean ones are reproducible with the same reference order as their prompts.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

take="${1:?take name, e.g. s6-shout (or --check)}"
lang="${2:-ko}"
out="${3:-}"

if [ "$take" = "--check" ]; then
  for t in s3-struggle s6-shout hug voice-woman; do
    case "$t" in
      s3-struggle) printf "%-12s %-2s %-46s -> %s\n" "$t" 4 "prompts/ko/s3-struggle.txt" "clips/s3-struggle-ko.mp4" ;;
      s6-shout)    printf "%-12s %-2s %-46s -> %s\n" "$t" 5 "prompts/ko/s6-shout.txt"    "clips/s6-shout-ko.mp4" ;;
      hug)         printf "%-12s %-2s %-46s -> %s\n" "$t" 5 "prompts/ko/hug.txt"          "clips/seg6-hug-ko.mp4" ;;
      voice-woman) printf "%-12s %-2s %-46s -> %s (9:16)\n" "$t" 5 "prompts/ko/voice-woman.txt" "voice-woman-ko.mp4" ;;
    esac
  done
  exit 0
fi

case "$take" in
  s3-struggle)
    imgs=(samples/woman_v2b_ref.jpg samples/sal_v3_ref.jpg samples/criminal_v1.jpg)
    prompt="prompts/ko/s3-struggle.txt"; dur=4; ratio=16:9
    default_out="clips/s3-struggle-ko.mp4" ;;
  s6-shout)
    imgs=(samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg samples/criminal_v1.jpg)
    prompt="prompts/ko/s6-shout.txt"; dur=5; ratio=16:9
    default_out="clips/s6-shout-ko.mp4" ;;
  hug)
    imgs=(samples/sal_v3_ref.jpg samples/woman_v2b_ref.jpg)
    prompt="prompts/ko/hug.txt"; dur=5; ratio=16:9
    default_out="clips/seg6-hug-ko.mp4" ;;
  voice-woman)
    imgs=(samples/woman_v2b_ref.jpg)
    prompt="prompts/ko/voice-woman.txt"; dur=5; ratio=9:16
    default_out="voice-woman-ko.mp4" ;;
  *) echo "unknown take: $take" >&2; exit 1 ;;
esac

case "$lang" in
  ko) ;;
  *) echo "this helper renders the Korean takes only (lang must be ko)" >&2; exit 1 ;;
esac
[ -n "$out" ] || out="$default_out"
[ -f "$prompt" ] || { echo "no prompt $prompt" >&2; exit 1; }

mkdir -p clips logs
args=(); for i in "${imgs[@]}"; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "$prompt" --duration "$dur" --resolution 720P --ratio "$ratio" \
  --out "$out" 2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
