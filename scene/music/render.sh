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
MODEL="$(aiv_conf model wan3.0-video)"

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

mkdir -p clips logs
args=()
for i in $refs_line; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 "$AIV_PY" "$AIV_REPO/tools/generate.py" "${args[@]}" \
  --model "$MODEL" --prompt-file "$prompt" --duration "$DURATION" \
  --resolution "$RES" --ratio "$RATIO" --no-audio --out "$out" \
  2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
