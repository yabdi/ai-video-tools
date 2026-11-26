#!/usr/bin/env bash
# Rebuild a cut from its shot list, then split it back into review segments.
#
#   aiv-build        English cut    shots.txt    -> final.mp4     segments/
#   aiv-build cn     Mandarin cut   shots-cn.txt -> final-cn.mp4  segments-cn/
#   aiv-build ko     Korean cut     shots-ko.txt -> final-ko.mp4    segments-ko/
#
# Regenerate ONE shot, update the shot list, run this; everything else is untouched.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut=${1:-en}
case "$cut" in
  en) shots=shots.txt    mix=mix-final.txt voice=voice-woman.mp4    score=noir_score.wav
      out=final.mp4      segs=segments      asm=assembled.mp4 ;;
  cn) shots=shots-cn.txt mix=mix-cn.txt    voice=voice-woman-cn.mp4 score=noir_score-cn.wav
      out=final-cn.mp4   segs=segments-cn   asm=assembled-cn.mp4 ;;
  ko) shots=shots-ko.txt mix=mix-ko.txt    voice=voice-woman-ko.mp4 score=noir_score.wav
      out=final-ko.mp4   segs=segments-ko   asm=assembled-ko.mp4 ;;
  *)  echo "usage: aiv-build [en|cn|ko]" >&2; exit 2 ;;
esac
for f in "$shots" "$mix" "$voice" "$score"; do
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done

# 1. concat the shots (video + Wan's native audio)
ffmpeg -v error -y -f concat -safe 0 -i "$shots" -c copy "$asm"

# 2. mix: native audio (0) + score (1) + the scream that opens the film (2)
ffmpeg -v error -y -i "$asm" -i "$score" -i "$voice" \
  -filter_complex_script "$mix" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac -b:a 192k -t 30.000 "$out"

# 3. review segments, cut at the real shot boundaries, not at 5 s multiples
mkdir -p "$segs"
names=(cab run struggle bin hit shout hug)
bounds=(0)
acc=0
while read -r f; do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
  acc=$(python3 -c "print(f'{$acc + $d:.3f}')")
  bounds+=("$acc")
done < <(grep -o "file '[^']*'" "$shots" | sed "s/file '//; s/'$//")
for i in 0 1 2 3 4 5 6; do
  start=${bounds[$i]}
  end=${bounds[$((i + 1))]}
  n=$(printf "%02d" $((i + 1)))
  ffmpeg -v error -y -ss "$start" -to "$end" -i "$out" \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k "$segs/${n}-${names[$i]}.mp4"
done

ffprobe -v error -show_entries format=duration -of csv=p=0 "$out"
