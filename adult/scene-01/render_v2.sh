#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
PY=../../.venv/bin/python
for i in $(seq -w 1 15); do
  shot="s$i"
  [ -f "clips/$shot.mp4" ] && { echo "=== $shot exists, skip ==="; continue; }
  echo "=== $shot $(date -u +%H:%M:%S) ==="
  if ! $PY render.py --shot "$shot" --prompt-dir prompts/v2 \
      --model minimax-h3-chili-reference-to-video --duration 5s --resolution 768P --ratio 16:9 \
      --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg --out "clips/$shot.mp4"; then
    echo "!!! $shot FAILED"
  fi
done
echo "=== v2 batch done $(date -u +%H:%M:%S) ==="
