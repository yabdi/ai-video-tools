#!/usr/bin/env bash
# Join scene-01's shots with short crossfades and lay the score under them.
#   aiv-build [out.mp4]
# Shots (a "-v2" re-shoot wins when present): s1 s2 s3 s3b s4
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

OUT="${1:-scene-01.mp4}"
FADE=0.4
pick() { for c in "clips/$1-v2.mp4" "clips/$1.mp4"; do [ -f "$c" ] && { echo "$c"; return; }; done; return 1; }

CLIPS=()
for s in s1 s2 s3 s3b s4; do
  c=$(pick "$s") || { echo "missing shot: $s" >&2; exit 1; }
  CLIPS+=("$c")
done
echo "order: ${CLIPS[*]}"

inputs=(); for c in "${CLIPS[@]}"; do inputs+=(-i "$c"); done
[ -f score.wav ] && inputs+=(-i score.wav)

# durations and running xfade offsets
DURS=(); for c in "${CLIPS[@]}"; do DURS+=("$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$c")"); done
OFFSETS=$(awk -v f="$FADE" -v d="${DURS[*]}" 'BEGIN{
  n=split(d,a," "); acc=0; out="";
  for(i=1;i<n;i++){ acc += a[i]-f; out = out (i>1?" ":"") sprintf("%.3f", acc) }
  printf "%s\n", out }')
read -r -a OFF <<< "$OFFSETS"
echo "offsets: ${OFF[*]}"

n=${#CLIPS[@]}
chain=""
for i in $(seq 0 $((n-1))); do chain+="[$i:v]scale=1280:720,setsar=1,fps=30[v$i];"; done
prev="v0"
for i in $(seq 1 $((n-1))); do
  off=${OFF[$((i-1))]}
  chain+="[$prev][v$i]xfade=transition=fade:duration=$FADE:offset=$off[x$i];"
  prev="x$i"
done
chain+="[$prev]format=yuv420p[v]"

# pass 1: picture only (the A/V graph in one command hits ENOSPC on a full disk)
VINPUTS=(); for c in "${CLIPS[@]}"; do VINPUTS+=(-i "$c"); done
TMP=".video.tmp.mp4"
ffmpeg -v error -y "${VINPUTS[@]}" -filter_complex "$chain" \
  -map "[v]" -c:v libx264 -crf 18 -preset slow "$TMP"

# pass 2: mux the score under it
if [ -f score.wav ]; then
  ffmpeg -v error -y -i "$TMP" -i score.wav -map 0:v -map 1:a \
    -c:v copy -c:a aac -b:a 192k -af "volume=1.15" -shortest "$OUT"
  rm -f "$TMP"
else
  mv "$TMP" "$OUT"
fi

ffprobe -v error -show_entries format=duration:stream=codec_type,width,height -of default=nw=1 "$OUT"
echo "wrote $OUT"
