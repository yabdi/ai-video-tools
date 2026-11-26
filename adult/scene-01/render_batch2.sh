#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
PY=../../.venv/bin/python
for spec in "s6 10s" "s7 10s" "s8 5s"; do
  set -- $spec
  echo "=== $1 ($2) $(date -u +%H:%M:%S) ==="
  if ! $PY render.py --shot "$1" --model wan-2-7-reference-to-video --duration "$2" \
      --resolution 720p --ref ../refs/sal_ref.jpg --ref ../refs/mina_ref.jpg \
      --out "clips/$1.mp4"; then
    echo "!!! $1 FAILED"
  fi
done
echo "=== done $(date -u +%H:%M:%S) ==="
