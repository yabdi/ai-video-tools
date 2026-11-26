#!/usr/bin/env bash
# Wait for the Venice API key to become spendable again, then finish the Mandarin cut.
#
# The key was capped mid-scene ("402 API key USD spend limit exceeded"), so the last 11
# beats + the s22 re-shoot could not be rendered. This script polls the free
# rate_limits endpoint (no charge) until accessPermitted flips true, then renders,
# builds and titles the cut. It does NOT upload — that stays a reviewed step.
#
#   ./resume-cn.sh          # poll every 60 s for up to 90 min
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
LOG=logs/resume-cn.log
mkdir -p logs
: > "$LOG"

permitted() {
  ( set -a; . ~/.config/venice/.env 2>/dev/null; set +a
    curl -s -H "Authorization: Bearer $VENICE_API_KEY" \
      "https://api.venice.ai/api/v1/api_keys/rate_limits" \
    | python3 -c "import json,sys;d=json.load(sys.stdin).get('data',{});print('yes' if d.get('accessPermitted') else 'no')" 2>/dev/null || echo no )
}

echo "waiting for the Venice key to become spendable — $(date -u +%H:%M:%S)" | tee -a "$LOG"
for i in $(seq 1 90); do
  if [ "$(permitted)" = "yes" ]; then
    echo "key spendable at $(date -u +%H:%M:%S) — rendering the last 12 Mandarin takes" | tee -a "$LOG"
    rm -f clips/s22-radiator-cn.mp4 logs/asr-s22-radiator-cn.json
    "$AIV_TOOLS/render-cn.sh" >> "$LOG" 2>&1
    echo "render finished $(date -u +%H:%M:%S); building" | tee -a "$LOG"
    "$AIV_TOOLS/build.sh" cn >> "$LOG" 2>&1 && "$AIV_TOOLS/title.sh" cn >> "$LOG" 2>&1
    echo "RESUME COMPLETE — $(date -u +%H:%M:%S)" | tee -a "$LOG"
    exit 0
  fi
  [ $((i % 5)) -eq 0 ] && echo "  [${i}m] still capped" >> "$LOG"
  sleep 60
done
echo "TIMEOUT after 90 min — key never became spendable" | tee -a "$LOG"
exit 3
