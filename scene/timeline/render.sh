#!/usr/bin/env bash
# Render scene-6 beats. Usage:
#   aiv-render                 # every missing beat, 6 at a time
#   aiv-render s07-translate   # one beat
#   aiv-render --all           # re-render everything (overwrites)
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
PY="$AIV_PY"
mkdir -p clips logs

loc_for() { awk -F'\t' -v s="$1" '$1==s{print $2}' location.tsv; }

render_one() {
  local shot="$1" loc out
  loc=$(loc_for "$shot"); [ -z "$loc" ] && { echo "!! no location for $shot"; return 1; }
  out="clips/$shot.mp4"
  echo "=== $shot ($loc) $(date -u +%H:%M:%S) ==="
  if $PY "$AIV_TOOLS/render.py" --shot "$shot" --loc "$loc" --out "$out" >> "logs/$shot.log" 2>&1; then
    echo "ok   $shot"
  else
    echo "FAIL $shot"; tail -3 "logs/$shot.log"
  fi
}
export -f render_one loc_for
export PY

shots=()
if [ "${1:-}" = "--all" ]; then
  mapfile -t shots < <(cut -f1 location.tsv)
elif [ $# -gt 0 ]; then
  shots=("$@")
else
  while IFS=$'\t' read -r shot _; do
    [ -s "clips/$shot.mp4" ] || shots+=("$shot")
  done < location.tsv
fi

[ ${#shots[@]} -eq 0 ] && { echo "nothing to render"; exit 0; }
printf '%s\n' "${shots[@]}" | xargs -P "${PARALLEL:-6}" -I{} bash -c 'render_one "$@"' _ {}
echo "=== wave done $(date -u +%H:%M:%S) ==="
