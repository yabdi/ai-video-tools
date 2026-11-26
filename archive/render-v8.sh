#!/usr/bin/env bash
# ./render-v8.sh <shot> <en|cn>  — corridor-only ending (door shut until he leaves)
set -euo pipefail
cd "$(dirname "$0")"
shot="${1:?}"; lang="${2:-en}"
case "$lang" in
  en) pdir="prompts/v8";    out="clips/$shot.mp4" ;;
  cn) pdir="prompts/v8-cn"; out="clips/$shot-cn.mp4" ;;
  *) echo "lang en|cn" >&2; exit 1 ;;
esac
[ -f "$pdir/$shot.txt" ] || { echo "no prompt $pdir/$shot.txt" >&2; exit 1; }
args=(--image samples/hall1_v1_ref.jpg --image samples/sal_v3_ref.jpg --image samples/woman_v2b_ref.jpg)
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py "${args[@]}" \
  --prompt-file "$pdir/$shot.txt" --duration 5 --resolution 720P --out "$out" \
  2>&1 | tee "logs/render-$shot-$lang-v8.log"
