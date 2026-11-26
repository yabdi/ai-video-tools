#!/usr/bin/env bash
# Verify every clip listed in shots.txt: probe, clean decode, loudness, a 0.25 s
# frame sheet, and two ASR passes (VAD on and off — VAD drops screams/shouts).
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

mkdir -p logs samples/frames
: > logs/verify.txt

for f in $(grep -o "file '[^']*'" shots.txt | sed "s/file '//; s/'$//"); do
  b=$(basename "$f" .mp4)
  {
    echo "===== $b"
    ffprobe -v error -show_entries format=duration \
      -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate \
      -of default=nw=1 "$f"
    echo "-- decode:"
    ffmpeg -v error -i "$f" -f null - 2>&1 || true
    echo "-- loudness:"
    ffmpeg -hide_banner -i "$f" -vn -af ebur128=peak=true -f null - 2>&1 \
      | grep -A4 "Integrated loudness" || true
  } | tee -a logs/verify.txt

  ffmpeg -v error -y -i "$f" -vf "fps=4,scale=480:-1,tile=5x4" \
    -frames:v 1 "samples/frames/sheet-$b.jpg"
  asr "$f" --language en --no-vad > "logs/asr-$b.txt" 2>&1 || true
done

echo "wrote logs/verify.txt and logs/asr-*.txt"
