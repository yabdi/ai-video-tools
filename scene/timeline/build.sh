#!/usr/bin/env bash
# Build one cut of a non-grid scene: beats are cut to speech, so their lengths come
# from beats.tsv rather than a fixed grid.
#
#   aiv-build          # English  -> final.mp4    + segments/
#   aiv-build cn       # Mandarin -> final-cn.mp4 + segments-cn/
#
# Episode-specific values are data in the scene folder, not code here:
#   gains.tsv    per-beat static gain, written by aiv-levels --write
#   beats*.tsv   measured beat start/length (written by aiv-timeline)
#   shots*.txt   the shot list per cut   mix-*.txt   the duck graph per cut
#   score*.wav   synthesized bed (aiv-score regenerates it)
#
# Stage 1 normalises every beat to its measured length (1280x720 / 30 fps / 48 kHz),
# so the concat is a stream copy. Stage 2 lays the score under the model-native
# dialogue, ducked at every spoken line. Stage 3 cuts one segment per beat.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

PY="$AIV_PY"
cut="${1:-en}"
case "$cut" in
  en) SHOTS=shots.txt;    BEATS=beats.tsv;    MIX=mix-final.txt; OUT=final.mp4;
      SEGDIR=segments;    SCORE=score.wav;    LANG=en ;;
  cn) SHOTS=shots-cn.txt; BEATS=beats-cn.tsv; MIX=mix-cn.txt;    OUT=final-cn.mp4;
      SEGDIR=segments-cn; SCORE=score-cn.wav; LANG=cn ;;
  *)  echo "usage: aiv-build [en|cn]" >&2; exit 2 ;;
esac

[ -f "$SHOTS" ] || { echo "missing $SHOTS" >&2; exit 1; }
if [ ! -f "$BEATS" ] || [ "$SHOTS" -nt "$BEATS" ]; then
  echo "== measuring beats ($LANG) =="
  $PY "$AIV_TOOLS/timeline.py" --lang "$LANG"
fi
TOTAL=$(awk -F"\t" '{s+=$3} END{printf "%.3f", s}' "$BEATS")
if [ ! -f "$SCORE" ] || [ "$SCORE" -ot "$BEATS" ]; then
  echo "== synthesizing score ($LANG, $TOTAL s) =="
  $PY "$AIV_REPO/$(aiv_conf score_gen scene/scores/episode.py)" --dur "$TOTAL" --out "$SCORE"
fi


mkdir -p normalized "$SEGDIR" logs

# ---- 1. normalise each beat to its measured length -------------------------
mapfile -t files < <(grep -o "file '[^']*'" "$SHOTS" | sed "s/file '//; s/'$//")
: > normalized/list.txt
i=0
for f in "${files[@]}"; do
  i=$((i + 1))
  n=$(printf "%02d" $i)
  name=$(basename "$f" .mp4)
  # Mandarin takes are suffixed: clips/s03-hello-cn.mp4 -> beats-cn.tsv key s03-hello-cn
  dur=$(awk -F'\t' -v s="$name" '$1==s{print $3}' "$BEATS")
  if [ -z "$dur" ]; then
    dur=$(awk -F'\t' -v s="${name%-cn}" '$1==s{print $3}' "$BEATS")
  fi
  [ -z "$dur" ] && { echo "no beat length for $name" >&2; exit 1; }
  g=$(aiv_gain "$name")
  ffmpeg -v error -y -i "$f" \
    -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,tpad=stop_mode=clone:stop_duration=1.0,setpts=PTS-STARTPTS" \
    -af "aresample=48000,volume=$g,apad=pad_dur=1.0,atrim=0:${dur},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.02,afade=t=out:st=$(python3 -c "print(max(0,${dur}-0.03))"):d=0.03" \
    -t "$dur" -r 30 \
    -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 \
    "normalized/$n.mp4"
  echo "file '$n.mp4'" >> normalized/list.txt
done

# ---- 2. concat -------------------------------------------------------------
ffmpeg -v error -y -f concat -safe 0 -i normalized/list.txt -c copy assembled.mp4

# ---- 3. mix native audio with the score ------------------------------------
ffmpeg -v error -y -i assembled.mp4 -i "$SCORE" \
  -filter_complex_script "$MIX" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac -b:a 192k -t "$TOTAL" "$OUT"

# ---- 4. one segment per beat, at the real boundaries -----------------------
mkdir -p "$SEGDIR"
i=0
while IFS=$'\t' read -r name start dur; do
  i=$((i + 1))
  n=$(printf "%02d" $i)
  ffmpeg -nostdin -v error -y -ss "$start" -i "$OUT" -t "$dur" \
    -vf "setpts=PTS-STARTPTS" \
    -af "atrim=0:${dur},asetpts=PTS-STARTPTS" \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k "$SEGDIR/${n}-${name}.mp4"
done < "$BEATS"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
echo "segments: $(ls "$SEGDIR"/*.mp4 | wc -l)  cut: $cut"
