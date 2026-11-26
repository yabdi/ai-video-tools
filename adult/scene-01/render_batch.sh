#!/usr/bin/env bash
# Render the extension shots S5-S8 on Venice with both references.
set -euo pipefail
cd "$(dirname "$0")"
PY=../../.venv/bin/python
for spec in "s5 10s" "s6 10s" "s7 10s" "s8 5s"; do
  set -- $spec
  shot=$1; dur=$2
  echo "=== $shot ($dur) $(date -u +%H:%M:%S) ==="
  $PY render.py --shot "$shot" --model wan-2-7-reference-to-video --duration "$dur" \
      --resolution 720p --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg \
      --out "clips/$shot.mp4"
done
echo "=== batch done $(date -u +%H:%M:%S) ==="
