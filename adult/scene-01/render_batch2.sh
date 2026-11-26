#!/usr/bin/env bash
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
PY="$AIV_PY"
for spec in "s6 10s" "s7 10s" "s8 5s"; do
  set -- $spec
  echo "=== $1 ($2) $(date -u +%H:%M:%S) ==="
  if ! $PY "$AIV_TOOLS/render.py" --shot "$1" --model wan-2-7-reference-to-video --duration "$2" \
      --resolution 720p --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg \
      --out "clips/$1.mp4"; then
    echo "!!! $1 FAILED"
  fi
done
echo "=== done $(date -u +%H:%M:%S) ==="
