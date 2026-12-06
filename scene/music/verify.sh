#!/usr/bin/env bash
# verify.sh — check a music cut before it leaves the machine.
#
#   aiv-verify
#
# Four things, all of them things that have been wrong on a real cut here:
#   1. the cut decodes clean        (exit 0 alone is not proof — see the grid lane)
#   2. the master hits the target   (integrated LUFS and true peak, read back)
#   3. every shot is long enough    (a take that landed truncated pads to a frozen shot)
#   4. a frame sheet, every N secs  (the only way to see a wrong face, a wrong room)
#
# It exits 1 when any check fails. A report that cannot measure is a failure, not a pass.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

OUT="$(aiv_conf out final.mp4)"
SEGDIR="$(aiv_conf segments segments)"
TARGET="$(aiv_conf target -14)"
PEAK="$(aiv_conf peak -1)"
EVERY="$(aiv_conf sheet_every 30)"
SONG="$(aiv_conf song)"
FPS="$(aiv_conf fps 30)"

[ -f "$OUT" ] || aiv_die "no $OUT — run aiv-build first"
mkdir -p logs samples
report="logs/verify.txt"
: > "$report"
fails=()

say() { printf '%s\n' "$*" | tee -a "$report"; }

# ---- 1. probe + clean decode -------------------------------------------------------
say "===== $OUT"
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate,sample_rate,channels \
  -of default=nw=1 "$OUT" | tee -a "$report"

rc=0
dec="$(ffmpeg -v error -i "$OUT" -f null - 2>&1)" || rc=$?
if [ "$rc" -eq 0 ] && [ -z "$dec" ]; then
  say "-- decode: clean"
else
  fails+=("decode")
  say "-- decode: FAILED (exit $rc)"
  printf '%s\n' "$dec" | tee -a "$report"
fi

# ---- 2. loudness -------------------------------------------------------------------
meas="$(ffmpeg -nostats -hide_banner -i "$OUT" -vn -af ebur128=peak=true -f null - 2>&1)"
i_lufs="$(printf '%s\n' "$meas" | awk '$1=="I:"{print $2; exit}')"
tp="$(printf '%s\n' "$meas" | awk '$1=="Peak:"{print $2; exit}')"
if [ -z "$i_lufs" ] || [ -z "$tp" ]; then
  fails+=("loudness")
  say "-- loudness: NO MEASUREMENT (no audio stream, or ebur128 produced nothing)"
else
  say "-- loudness: ${i_lufs} LUFS integrated, ${tp} dBFS true peak (target ${TARGET} / ${PEAK})"
  # Over the target is a failure (a loud master clips on playback). Under it is only a
  # failure when nothing was mastered at all: a peaky track cannot reach the target by
  # gain alone without a compressor, and 1–2 LU under is normal for one.
  if awk -v a="$i_lufs" -v t="$TARGET" 'BEGIN{exit !(a > t + 0.8)}'; then
    fails+=("loud"); say "   ! integrated loudness is above the target — too hot"
  elif awk -v a="$i_lufs" -v t="$TARGET" 'BEGIN{exit !(a < t - 3.0)}'; then
    fails+=("loud"); say "   ! ${i_lufs} LUFS is more than 3 LU under ${TARGET} — is this mastered?"
  elif awk -v a="$i_lufs" -v t="$TARGET" 'BEGIN{exit !(a < t - 0.8)}'; then
    say "   note: ${i_lufs} LUFS, a little under ${TARGET} (peak-limited material)"
  fi
  if awk -v p="$tp" -v m="$PEAK" 'BEGIN{exit !(p>m+0.2)}'; then
    fails+=("peak"); say "   ! true peak is above ${PEAK} dBFS"
  fi
fi

# ---- 3. every shot long enough for the cut it carries -------------------------------
if [ -f cuts.tsv ] && [ -n "$SONG" ]; then
  while IFS=$'\t' read -r shot start frames; do
    case "$shot" in \#*) continue ;; esac
    clip="clips/$shot.mp4"
    if [ ! -f "$clip" ]; then
      fails+=("missing:$shot")
      say "-- $shot: clips/$shot.mp4 is MISSING"
      continue
    fi
    cdur="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$clip" < /dev/null)"
    need="$(awk -v f="$frames" -v r="$FPS" 'BEGIN{printf "%.2f", f/r}')"
    if awk -v c="$cdur" -v n="$need" 'BEGIN{exit !(c < n - 0.02)}'; then
      fails+=("short:$shot")
      say "-- $shot: ${cdur}s of take for ${need}s of cut — the tail is a frozen frame"
    else
      say "-- $shot: ${cdur}s take for ${need}s cut   ok"
    fi
  done < cuts.tsv
fi

# ---- 3b. the master is as long as the song --------------------------------------
if [ -n "$SONG" ] && [ -f "$SONG" ]; then
  sd="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$SONG" < /dev/null)"
  md="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT" < /dev/null)"
  if awk -v a="$md" -v b="$sd" 'BEGIN{d=a-b; if(d<0)d=-d; exit !(d>0.5)}'; then
    fails+=("duration")
    say "-- duration: master ${md}s vs song ${sd}s — more than 0.5 s apart"
  else
    say "-- duration: master ${md}s, song ${sd}s   ok"
  fi
fi

# ---- 4. segments + a frame sheet ---------------------------------------------------
shots="$(grep -vcE '^[[:space:]]*(#|$)' shots.tsv || true)"
segs="$(find "$SEGDIR" -name '*.mp4' 2>/dev/null | wc -l)"
if [ "$segs" -ne "$shots" ]; then
  fails+=("segments")
  say "-- segments: $segs on disk for $shots shots"
else
  say "-- segments: $segs for $shots shots   ok"
fi

ffmpeg -v error -y -i "$OUT" -vf "fps=1/${EVERY},scale=320:-1,tile=6x4" \
  -frames:v 1 samples/sheet.jpg
say "-- sheet: samples/sheet.jpg (one frame every ${EVERY}s)"

echo
if [ "${#fails[@]}" -gt 0 ]; then
  echo "verify: FAILED — ${fails[*]}" | tee -a "$report" >&2
  exit 1
fi
echo "verify: ok" | tee -a "$report"
