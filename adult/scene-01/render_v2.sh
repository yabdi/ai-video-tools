#!/usr/bin/env bash
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
PY="$AIV_PY"
for i in $(seq -w 1 15); do
  shot="s$i"
  [ -f "clips/$shot.mp4" ] && { echo "=== $shot exists, skip ==="; continue; }
  echo "=== $shot $(date -u +%H:%M:%S) ==="
  if ! $PY "$AIV_TOOLS/render.py" --shot "$shot" --prompt-dir prompts/v2 \
      --model minimax-h3-chili-reference-to-video --duration 5s --resolution 768P --ratio 16:9 \
      --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg --out "clips/$shot.mp4"; then
    echo "!!! $shot FAILED"
  fi
done
echo "=== v2 batch done $(date -u +%H:%M:%S) ==="
