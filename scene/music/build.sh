#!/usr/bin/env bash
# build.sh — cut a music video on the song's bar grid, then master it.
#
#   aiv-build                 # -> final.mp4 + segments/
#   aiv-build --check         # resolve the plan and print it, encode nothing
#
# The difference from the grid lane: the grid is the MUSIC, not a fixed shot length.
# Every cut sits on a bar line (plan.py), the picture is the only thing built here and
# the song is laid underneath as a single mastered file — there is no dialogue to level,
# no score to synthesise and no ducking.
#
# Data (all in the project folder, none of it in this script):
#   build.conf   song= bpm= phase= beats_per_bar= split_bars= punch= grade=
#                target= peak= fade_in= fade_out= out= segments=
#   beats.conf   written by `aiv-beats`: bpm= phase= bar= duration= bars=
#   shots.tsv    <shot> TAB <bars>          one row per cut, in order
#   clips/       <shot>.mp4                 one take per row
#   names.txt    optional display name per shot, used in the segment filenames
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1

SONG="$(aiv_conf song)"
OUT="$(aiv_conf out final.mp4)"
SEGDIR="$(aiv_conf segments segments)"
FPS="$(aiv_conf fps 30)"
SIZE="$(aiv_conf size 1280x720)"
W="${SIZE%x*}"; H="${SIZE#*x}"
PUNCH="$(aiv_conf punch 0.85)"
TARGET="$(aiv_conf target -14)"
PEAK="$(aiv_conf peak -1)"
FADE_IN="$(aiv_conf fade_in 0.45)"
FADE_OUT="$(aiv_conf fade_out 1.8)"
CRF="$(aiv_conf crf 17)"
# One grade for the whole cut is what makes separately rendered takes look like one
# film. It is data: replace the chain in build.conf with your own.
GRADE="$(aiv_conf grade "curves=all='0/0.015 0.25/0.235 0.75/0.775 1/0.985',eq=contrast=1.045:saturation=1.07:gamma=0.99,vignette=PI/5,noise=alls=3:allf=t+u")"

[ -n "$SONG" ] || aiv_die "build.conf has no song= — point it at the track this cut is built on"
[ -f "$SONG" ] || aiv_die "missing song: $SONG"

mkdir -p logs normalized "$SEGDIR" samples
: > logs/build.log

echo "== plan"
"$AIV_PY" "$AIV_TOOLS/plan.py" | tee -a logs/build.log
if [ "$CHECK" = "1" ]; then
  echo "-- check only: nothing encoded"
  awk -F'\t' '{printf "%-6s %-10s %5s frames  %s\n", $5, $1, $3, ($4==1?"punch":"full")}' segs.plan.tsv | head -12
  exit 0
fi

# ---- 1. encode every segment: fps, size, punch-in on alternate halves, grade -------
echo "== segments"
i=0
: > normalized/list.txt
while IFS=$'\t' read -r clip src frames punch name; do
  case "$clip" in \#*) continue ;; esac
  i=$((i + 1))
  vf="fps=${FPS},scale=${W}:${H}:flags=lanczos,setsar=1"
  if [ "$punch" = "1" ]; then
    vf="${vf},crop=iw*${PUNCH}:ih*${PUNCH},scale=${W}:${H}:flags=lanczos"
  fi
  vf="${vf},${GRADE},tpad=stop_mode=clone:stop_duration=2"
  ffmpeg -nostdin -v error -y -ss "$src" -i "$clip" -vf "$vf" -frames:v "$frames" -an \
    -c:v libx264 -crf 16 -preset medium -pix_fmt yuv420p "normalized/${name}.mp4" \
    2>>logs/build.log
  echo "file '${name}.mp4'" >> normalized/list.txt
done < segs.plan.tsv
echo "   ${i} segments"

# ---- 2. concat (identical streams, so a stream copy is safe) ----------------------
ffmpeg -v error -y -f concat -safe 0 -i normalized/list.txt -c copy assembled.mp4 2>>logs/build.log

TOTAL="$(ffprobe -v error -show_entries format=duration -of csv=p=0 assembled.mp4)"

# ---- 3. master the song under the picture -----------------------------------------
# Static gain to the target, then a true-peak limiter; loudnorm would pump a music bed.
# Material whose transients hit the limiter lands a little under the target, so the
# master is measured and the audio re-cut once with the difference — the picture is
# copied, not re-encoded.
meas="$(ffmpeg -nostats -hide_banner -i "$SONG" -vn -af ebur128=peak=true -f null - 2>&1)"
I_LUFS="$(printf '%s\n' "$meas" | awk '$1=="I:"{print $2; exit}')"
PK_DBFS="$(printf '%s\n' "$meas" | awk '$1=="Peak:"{print $2; exit}')"
[ -n "$I_LUFS" ] || aiv_die "could not measure $SONG — is there an audio stream?"

GAIN="$(awk -v t="$TARGET" -v i="$I_LUFS" 'BEGIN{printf "%.2f", t-i}')"
LIMIT="$(awk -v p="$PEAK" 'BEGIN{printf "%.4f", exp(p*log(10)/20)}')"
FADE_ST="$(awk -v d="$TOTAL" -v f="$FADE_OUT" 'BEGIN{printf "%.3f", d-f}')"
{
  echo "-- song $SONG: ${I_LUFS} LUFS, peak ${PK_DBFS} dBFS"
  echo "-- gain ${GAIN} dB -> ${TARGET} LUFS, limiter ${LIMIT} (${PEAK} dBTP)"
} | tee -a logs/build.log

audio_filter() {  # gain-dB
  printf '[1:a]volume=%sdB,alimiter=limit=%s:level=disabled,afade=t=in:st=0:d=%s,afade=t=out:st=%s:d=%s[a]' \
    "$1" "$LIMIT" "$FADE_IN" "$FADE_ST" "$FADE_OUT"
}

ffmpeg -v error -y -i assembled.mp4 -i "$SONG" -filter_complex \
  "[0:v]fade=t=in:st=0:d=${FADE_IN},fade=t=out:st=${FADE_ST}:d=${FADE_OUT}[v];$(audio_filter "$GAIN")" \
  -map "[v]" -map "[a]" -c:v libx264 -crf "$CRF" -preset slow -pix_fmt yuv420p \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart -t "$TOTAL" "$OUT" 2>>logs/build.log

TMP="${OUT%.*}.tmp.${OUT##*.}"
prev=""
for _pass in 1 2; do
  m_i="$(ffmpeg -nostats -hide_banner -i "$OUT" -vn -af ebur128=peak=true -f null - 2>&1 \
          | awk '$1=="I:"{print $2; exit}')"
  [ -n "$m_i" ] || break
  delta="$(awk -v t="$TARGET" -v i="$m_i" 'BEGIN{d=t-i; printf "%.2f", (d<0?-d:d)}')"
  if awk -v d="$delta" 'BEGIN{exit !(d<0.35)}'; then break; fi
  # a peaky track cannot be pushed to the target by gain alone — the limiter just
  # shaves harder and the integrated level stops moving. Stop when it stops improving.
  if [ -n "$prev" ] && awk -v a="$delta" -v b="$prev" 'BEGIN{exit !(a>=b)}'; then
    echo "-- loudness is peak-limited at $m_i LUFS; ${TARGET} is out of reach without compression" \
      | tee -a logs/build.log
    break
  fi
  prev="$delta"
  GAIN="$(awk -v g="$GAIN" -v t="$TARGET" -v i="$m_i" 'BEGIN{printf "%.2f", g + (t-i)}')"
  echo "-- measured $m_i LUFS in the master, re-cutting audio at ${GAIN} dB" | tee -a logs/build.log
  ffmpeg -v error -y -i "$OUT" -i "$SONG" -filter_complex "$(audio_filter "$GAIN")" \
    -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 320k -ar 48000 \
    -movflags +faststart "$TMP" 2>>logs/build.log
  mv "$TMP" "$OUT"
done

# ---- 4. one review segment per cut, at the bar boundaries -------------------------
n=0
while IFS=$'\t' read -r shot start frames; do
  case "$shot" in \#*) continue ;; esac
  n=$((n + 1))
  ss="$(awk -v f="$start" -v r="$FPS" 'BEGIN{printf "%.4f", f/r}')"
  label="$(sed -n "${n}p" names.txt 2>/dev/null || true)"
  [ -n "$label" ] || label="$shot"
  ffmpeg -nostdin -v error -y -ss "$ss" -i "$OUT" -frames:v "$frames" -an \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    "$SEGDIR/$(printf '%02d' "$n")-${label}.mp4" 2>>logs/build.log
done < cuts.tsv

echo "== done"
ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
printf '   %s segments in %s/\n' "$n" "$SEGDIR"
