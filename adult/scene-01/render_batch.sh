#!/usr/bin/env bash
# Render the extension shots S5-S8 on Venice with both references.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
PY="$AIV_PY"
for spec in "s5 10s" "s6 10s" "s7 10s" "s8 5s"; do
  set -- $spec
  shot=$1; dur=$2
  echo "=== $shot ($dur) $(date -u +%H:%M:%S) ==="
  $PY "$AIV_TOOLS/render.py" --shot "$shot" --model wan-2-7-reference-to-video --duration "$dur" \
      --resolution 720p --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg \
      --out "clips/$shot.mp4"
done
echo "=== batch done $(date -u +%H:%M:%S) ==="
