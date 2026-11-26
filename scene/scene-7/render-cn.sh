#!/usr/bin/env bash
# Render the Mandarin takes of scene 6. Wordless beats are shared with the English cut
# and are never re-rendered.
#
#   ./render-cn.sh                    # every missing Mandarin beat, 6 at a time
#   ./render-cn.sh s07-translate      # one beat
set -uo pipefail
cd "$(dirname "$0")"
PY=../.venv/bin/python
mkdir -p clips logs

loc_for() { awk -F'\t' -v s="$1" '$1==s{print $2}' location.tsv; }

render_one() {
  local shot="$1" loc out
  [ -f "prompts/cn/$shot.txt" ] || { echo "no cn prompt for $shot"; return 0; }
  loc=$(loc_for "$shot"); [ -z "$loc" ] && { echo "!! no location for $shot"; return 1; }
  out="clips/$shot-cn.mp4"
  echo "=== $shot cn ($loc) $(date -u +%H:%M:%S) ==="
  if $PY render.py --shot "$shot" --prompt-dir prompts/cn --loc "$loc" --out "$out" \
        >> "logs/$shot-cn.log" 2>&1; then
    echo "ok   $shot-cn"
  else
    echo "FAIL $shot-cn"; tail -3 "logs/$shot-cn.log"
  fi
}
export -f render_one loc_for
export PY

shots=()
if [ $# -gt 0 ]; then
  shots=("$@")
else
  for f in prompts/cn/*.txt; do
    shot=$(basename "$f" .txt)
    [ -s "clips/$shot-cn.mp4" ] || shots+=("$shot")
  done
fi

[ ${#shots[@]} -eq 0 ] && { echo "nothing to render"; exit 0; }
printf '%s\n' "${shots[@]}" | xargs -P "${PARALLEL:-6}" -I{} bash -c 'render_one "$@"' _ {}
echo "=== cn wave done $(date -u +%H:%M:%S) ==="
