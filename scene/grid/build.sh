#!/usr/bin/env bash
# Build one cut of a fixed-grid scene: every shot exactly SHOT_LEN seconds, so the
# accumulated boundaries ARE the segment boundaries.
#
#   aiv-build          # English  -> final.mp4    + segments/
#   aiv-build cn       # Mandarin -> final-cn.mp4 + segments-cn/
#   aiv-build ko       # Korean   -> final-ko.mp4 + segments-ko/
#
# Everything episode-specific is data in the scene folder, not code here:
#   build.conf   shot_len=, score=, room= (optional second mix input)
#   gains.tsv    per-beat static gain, written by aiv-levels --write
#   shots*.txt   the shot list per cut   mix-*.txt   the duck graph per cut
#
# Stage 1 normalises every shot to exactly SHOT_LEN (1280x720 / 30 fps / 48 kHz) so
# the concat is a stream copy. Stage 2 lays the score (and room bed) under the
# model-native dialogue. Stage 3 cuts one segment per shot at the grid boundaries.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"
case "$cut" in
  en) SHOTS=shots.txt;    MIX=mix-final.txt; OUT=final.mp4;    SEGDIR=segments ;;
  cn) SHOTS=shots-cn.txt; MIX=mix-cn.txt;    OUT=final-cn.mp4; SEGDIR=segments-cn ;;
  ko) SHOTS=shots-ko.txt; MIX=mix-ko.txt;    OUT=final-ko.mp4; SEGDIR=segments-ko ;;
  *)  echo "usage: aiv-build [en|cn|ko]" >&2; exit 2 ;;
esac
for f in "$SHOTS" "$MIX"; do
  [ -f "$f" ] || { echo "missing $f — this cut is not built yet" >&2; exit 1; }
done

SHOT_LEN="$(aiv_conf shot_len 5.000)"
SCORE="$(aiv_conf score)"
ROOM="$(aiv_conf room)"
[ -n "$SCORE" ] || { echo "build.conf has no score= — nothing to mix" >&2; exit 1; }
[ -f "$SCORE" ] || { echo "missing score: $SCORE" >&2; exit 1; }
if [ -n "$ROOM" ] && [ ! -f "$ROOM" ]; then
  echo "missing room bed: $ROOM" >&2; exit 1
fi

mkdir -p normalized "$SEGDIR" logs
TOTAL=$(printf "%d.000" "$(( $(grep -c '^file ' "$SHOTS") * ${SHOT_LEN%.*} ))")

# ---- 1. normalise each shot to exactly SHOT_LEN ----------------------------
mapfile -t files < <(grep -o "file '[^']*'" "$SHOTS" | sed "s/file '//; s/'$//")
: > normalized/list.txt
i=0
for f in "${files[@]}"; do
  i=$((i + 1))
  n=$(printf "%02d" "$i")
  g=$(aiv_gain "$(basename "$f" .mp4)")
  ffmpeg -v error -y -i "$f" \
    -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,tpad=stop_mode=clone:stop_duration=1.0,setpts=PTS-STARTPTS" \
    -af "aresample=48000,volume=$g,apad=pad_dur=1.0,atrim=0:${SHOT_LEN},asetpts=PTS-STARTPTS" \
    -t "$SHOT_LEN" -r 30 \
    -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 \
    "normalized/$n.mp4"
  echo "file '$n.mp4'" >> normalized/list.txt
done

# ---- 2. concat (uniform streams, so a stream copy is safe) ------------------
ffmpeg -v error -y -f concat -safe 0 -i normalized/list.txt -c copy assembled.mp4

# ---- 3. mix native audio with the score and, where there is one, the room bed
inputs=(-i assembled.mp4 -i "$SCORE")
[ -n "$ROOM" ] && inputs+=(-i "$ROOM")
ffmpeg -v error -y "${inputs[@]}" \
  -filter_complex_script "$MIX" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac -b:a 192k -t "$TOTAL" "$OUT"

# ---- 4. one segment per shot, exactly SHOT_LEN -----------------------------
for i in $(seq 0 $((i - 1))); do
  start=$(python3 -c "print(f'{${i} * ${SHOT_LEN} + 0:.3f}')")
  n=$(printf "%02d" $((i + 1)))
  # names.txt is the display name per shot (data); fall back to the clip filename
  name=$(sed -n "$((i + 1))p" names.txt 2>/dev/null)
  [ -n "$name" ] || name=$(basename "${files[$i]}" .mp4 | sed 's/^s[0-9]*-//')
  # exactly SHOT_LEN at 30 fps, audio trimmed to the same window
  ffmpeg -v error -y -ss "$start" -i "$OUT" -t "$SHOT_LEN" \
    -frames:v "$(python3 -c "print(round(${SHOT_LEN} * 30))")" \
    -vf "setpts=PTS-STARTPTS" \
    -af "atrim=0:${SHOT_LEN},asetpts=PTS-STARTPTS" \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k "$SEGDIR/${n}-${name}.mp4"
done

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
for s in "$SEGDIR"/*.mp4; do
  printf "%-30s %s s %s fr\n" "$s" \
    "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s")" \
    "$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$s")"
done
