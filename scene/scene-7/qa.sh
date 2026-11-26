#!/usr/bin/env bash
# Continuity QA for this scene. Two gates:
#   ./qa.sh cut                  the assembled cut, before titling/publishing
#   ./qa.sh take clips/sX.mp4 sX one fresh take, right after it renders
#   ./qa.sh free                 lint + local CV only, no API call
set -uo pipefail
cd "$(dirname "$0")"
PY=../.venv/bin/python
QA=../qa.py
case "${1:-cut}" in
  take) shift
        clip=${1:?usage: qa.sh take clips/<shot>.mp4 [shot]}
        shot=${2:-}
        exec $PY $QA --scene . --clip "$clip" ${shot:+--shot "$shot"} --all ;;
  cut)  exec $PY $QA --scene . --all ;;
  free) exec $PY $QA --scene . --lint --cv ;;
  *)    echo "usage: qa.sh [cut | take <clip> [shot] | free]" >&2; exit 2 ;;
esac
