#!/usr/bin/env bash
# Frame-locked chain: rebuild movement IV (scene 5) as ONE continuous shot.
#
# s1-clock gets a new beat (she sips, Sal describes the book) and s7-smile gets a
# corrected eye-line; the two new prompts force a re-chain of all seven beats because
# each is rendered with --media-type first_frame = the previous beat's LAST frame, so
# seat state, the book, the chairs and the people stay pixel-identical at every cut.
#
#   ./chain-scene5.sh    # renders s1-clock..s7-smile, ~25 min
set -euo pipefail

# --- ai-video-tools prelude: find the repo; the working tree is where we run -----
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_repo
ROOT="${AIV_DIR:-$PWD}"      # the working tree — run from ~/my-ai-video
VENV="$AIV_PY"
GEN="$AIV_REPO/tools/generate.py"
PROMPTS="$ROOT/Film/06_assembly/chain-prompts"
CHAIN="$ROOT/.chain"
mkdir -p "$CHAIN"
LOG="$CHAIN/chain-scene5.log"
: > "$LOG"

STEPS=(
  "scene 5:s1-clock"
  "scene 5:s2-go"
  "scene 5:s3-ask"
  "scene 5:s4-why"
  "scene 5:s5-gift"
  "scene 5:s6-hug"
  "scene 5:s7-smile"
)

# The anchor is the last movement-III beat, already locked and good.
LAST="$ROOT/scene 4/clips/s12-talk.mp4"

say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }

i=0
for step in "${STEPS[@]}"; do
  i=$((i + 1))
  scene="${step%%:*}"; beat="${step##*:}"
  say "== step $i/7  $scene/$beat  (from $LAST)"

  ffmpeg -v error -y -ss 4.9 -i "$LAST" -frames:v 1 "$CHAIN/last.jpg"

  cd "$ROOT/$scene"
  "$VENV" "$GEN" --image "$CHAIN/last.jpg" --media-type first_frame \
    --prompt-file "$PROMPTS/$beat.txt" --duration 5 --resolution 720P \
    --out "clips/$beat.mp4" >> "$LOG" 2>&1
  say "    wrote clips/$beat.mp4"

  LAST="$ROOT/$scene/clips/$beat.mp4"
done

say "chain-scene5 complete"
