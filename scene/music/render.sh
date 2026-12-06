#!/usr/bin/env bash
# render.sh — render one take from refs.tsv and prompts/<shot>.txt.
#
#   aiv-render s07                 -> clips/s07.mp4
#   aiv-render s07 clips/s07-v2.mp4
#   aiv-render --check             # the resolved prompt, references and output per shot
#
# Re-takes are the normal case in a music lane: change the prompt file, render the one
# shot, rebuild. Which references a shot gets is data — refs.tsv maps shot -> plates in
# Image-N order, and only the people in frame belong there (an unused reference still
# gets rendered into the shot).
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

shot="${1:?shot name, e.g. s07 (or --check)}"
DURATION="$(aiv_conf duration 8)"
RES="$(aiv_conf resolution 720P)"
RATIO="$(aiv_conf ratio 16:9)"
MODEL="$(aiv_conf model auto)"

if [ "$shot" = "--check" ]; then
  while read -r s _bars; do
    case "$s" in \#*|"") continue ;; esac
    refs="$(awk -F'\t' -v k="$s" '$1==k{print $2; exit}' refs.tsv 2>/dev/null)"
    printf "%-10s %-44s -> clips/%s.mp4   [%s]\n" \
      "$s" "prompts/$s.txt" "$s" "${refs// /, }${refs:+}"
  done < shots.tsv
  exit 0
fi

prompt="prompts/$shot.txt"
[ -f "$prompt" ] || aiv_die "no prompt: $prompt"
refs_line="$(awk -F'\t' -v k="$shot" '$1==k{print $2; exit}' refs.tsv 2>/dev/null)"
out="${2:-clips/$shot.mp4}"

# model=auto: the cheapest model that can hold this shot. A shot with no plate (aerial,
# insert, crowd) has nothing to keep consistent, so it goes to Wan 2.2 text-to-video at
# 480P ($0.02/s). A shot with a plate is identity work: Wan 2.2 takes one image as a FIRST
# FRAME, which would animate the studio plate, so it stays on Wan 3.0's references. Pin
# model=/resolution= to override.
if [ "$MODEL" = "auto" ]; then
  n_refs=$(awk -v s="$refs_line" 'BEGIN{print s==""?0:split(s,a," ")}')
  if [ "$n_refs" -gt 0 ]; then
    MODEL="wan3.0-video"; RES="$(aiv_conf resolution 720P)"
  else
    MODEL="wan2.2-t2v-plus"; RES="480P"
    aiv_conf size >/dev/null && SIZE_ARG="$(aiv_conf size)"
  fi
  [ -n "${SIZE_ARG:-}" ] || SIZE_ARG=""
fi
price="$(aiv_price "$MODEL" "$RES")"
if [ -n "$price" ]; then
  # Wan 2.2 is fixed 5 s, whatever duration was asked for
  BILLED="$DURATION"
  case "$MODEL" in wan2.2-*) [ "$DURATION" -gt 5 ] && BILLED=5 ;; esac
  echo "$shot: $MODEL $RES ${BILLED}s ≈ \$$(awk -v p="$price" -v d="$BILLED" 'BEGIN{printf "%.2f", p*d}')"
fi

mkdir -p clips logs
args=()
for i in $refs_line; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 "$AIV_PY" "$AIV_REPO/tools/generate.py" "${args[@]}" \
  --model "$MODEL" --prompt-file "$prompt" --duration "$DURATION" \
  --resolution "$RES" --ratio "$RATIO" --no-audio --out "$out" \
  2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
