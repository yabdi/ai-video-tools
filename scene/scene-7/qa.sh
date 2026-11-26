#!/usr/bin/env bash
# Continuity QA for this scene. Two gates:
#   aiv-qa cut                  the assembled cut, before titling/publishing
#   aiv-qa take clips/sX.mp4 sX one fresh take, right after it renders
#   aiv-qa free                 lint + local CV only, no API call
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
PY="$AIV_PY"
QA="$AIV_REPO/tools/qa.py"
case "${1:-cut}" in
  take) shift
        clip=${1:?usage: qa.sh take clips/<shot>.mp4 [shot]}
        shot=${2:-}
        exec $PY $QA --scene . --clip "$clip" ${shot:+--shot "$shot"} --all ;;
  cut)  exec $PY $QA --scene . --all ;;
  free) exec $PY $QA --scene . --lint --cv ;;
  *)    echo "usage: qa.sh [cut | take <clip> [shot] | free]" >&2; exit 2 ;;
esac
