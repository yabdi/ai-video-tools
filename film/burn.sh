#!/usr/bin/env bash
# Burn the English subtitles into the Korean cut.
#
#   aiv-film-burn     ../07_masters/take-her-home-ko.mp4 + ../08_deliverables/subtitles/take-her-home-en.srt
#                 -> ../07_masters/take-her-home-ko-en.mp4
#
# Re-encodes video only (CRF 18), audio is copied untouched, so the mix that was
# verified stays byte-identical.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

[ -f ../07_masters/take-her-home-ko.mp4 ] || { echo "missing ../07_masters/take-her-home-ko.mp4 — run "$AIV_TOOLS/build.sh" ko" >&2; exit 1; }
[ -f ../08_deliverables/subtitles/take-her-home-en.srt ] || { echo "missing ../08_deliverables/subtitles/take-her-home-en.srt — run subs.py" >&2; exit 1; }

ffmpeg -v error -y -i ../07_masters/take-her-home-ko.mp4 \
  -vf "subtitles=../08_deliverables/subtitles/take-her-home-en.srt:force_style='FontName=DejaVu Sans,FontSize=21,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,MarginV=26,Alignment=2'" \
  -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p -profile:v high \
  -c:a copy -frames:v 2700 -movflags +faststart ../07_masters/take-her-home-ko-en.mp4

ffprobe -v error -show_entries format=duration,size -of default=nw=1 ../07_masters/take-her-home-ko-en.mp4
