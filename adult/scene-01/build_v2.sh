#!/usr/bin/env bash
# Build the v2 (Chili) cut: 15 x 5 s beats, 0.4 s crossfades, score underneath.
# Two passes: picture first, then mux (a combined A/V graph hits ENOSPC on a full disk).
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

OUT="${1:-scene-01-v2.mp4}"
FADE=0.4
CLIPS=(); for i in $(seq -w 1 15); do
  c="clips/s$i.mp4"
  [ -f "$c" ] || { echo "missing $c" >&2; exit 1; }
  CLIPS+=("$c")
done

inputs=(); for c in "${CLIPS[@]}"; do inputs+=(-i "$c"); done
DURS=(); for c in "${CLIPS[@]}"; do DURS+=("$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$c")"); done
OFFSETS=$(awk -v f="$FADE" -v d="${DURS[*]}" 'BEGIN{
  n=split(d,a," "); acc=0; out="";
  for(i=1;i<n;i++){ acc += a[i]-f; out = out (i>1?" ":"") sprintf("%.3f", acc) }
  printf "%s\n", out }')
read -r -a OFF <<< "$OFFSETS"

n=${#CLIPS[@]}
chain=""
for i in $(seq 0 $((n-1))); do chain+="[$i:v]scale=1344:768,setsar=1,fps=30[v$i];"; done
prev="v0"
for i in $(seq 1 $((n-1))); do
  chain+="[$prev][v$i]xfade=transition=fade:duration=$FADE:offset=${OFF[$((i-1))]}[x$i];"
  prev="x$i"
done
chain+="[$prev]format=yuv420p[v]"

TMP=".video-v2.tmp.mp4"
ffmpeg -v error -y "${inputs[@]}" -filter_complex "$chain" -map "[v]" \
  -c:v libx264 -crf 18 -preset slow "$TMP"

if [ -f score-v2.wav ]; then
  ffmpeg -v error -y -i "$TMP" -i score-v2.wav -map 0:v -map 1:a \
    -c:v copy -c:a aac -b:a 192k -af "volume=1.15" -shortest "$OUT"
  rm -f "$TMP"
else
  mv "$TMP" "$OUT"
fi

ffprobe -v error -show_entries format=duration:stream=codec_type,width,height -of default=nw=1 "$OUT"
echo "wrote $OUT"
