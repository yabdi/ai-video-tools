#!/usr/bin/env bash
# Frame-locked chain: rebuild the diner 07–12 and the ending as ONE continuous shot.
#
# Each beat is rendered with --media-type first_frame = the previous beat's LAST frame,
# so seat state, the book, the chairs and the people are pixel-identical at every cut.
# Sequential by construction — no parallelism, each step waits on the previous frame.
#
#   ./chain-diner.sh          # renders s8..s12 (scene 4) + s1..s7 (scene 5), ~40 min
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
LOG="$CHAIN/chain.log"
: > "$LOG"

# (scene, beat) — the anchor s7-cross.mp4 in scene 4 is already rendered and good.
STEPS=(
  "scene 4:s8-ask"
  "scene 4:s9-sit"
  "scene 4:s10-names"
  "scene 4:s11-thanks"
  "scene 4:s12-talk"
  "scene 5:s1-clock"
  "scene 5:s2-go"
  "scene 5:s3-ask"
  "scene 5:s4-why"
  "scene 5:s5-gift"
  "scene 5:s6-hug"
  "scene 5:s7-smile"
)

LAST="$ROOT/scene 4/clips/s7-cross.mp4"

say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }

i=0
for step in "${STEPS[@]}"; do
  i=$((i + 1))
  scene="${step%%:*}"; beat="${step##*:}"
  say "== step $i/12  $scene/$beat  (from $LAST)"

  # 1. last frame of the previous take
  ffmpeg -v error -y -ss 4.9 -i "$LAST" -frames:v 1 "$CHAIN/last.jpg"

  # 2. render this beat locked to that frame
  cd "$ROOT/$scene"
  "$VENV" "$GEN" --image "$CHAIN/last.jpg" --media-type first_frame \
    --prompt-file "$PROMPTS/$beat.txt" --duration 5 --resolution 720P \
    --out "clips/$beat.mp4" >> "$LOG" 2>&1
  say "    wrote clips/$beat.mp4"

  LAST="$ROOT/$scene/clips/$beat.mp4"
done

say "chain complete"
