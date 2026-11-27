#!/usr/bin/env bash
# Cut the 19 review segments for one 90 s cut, from the cut's existing master.
#
#   aiv-film-segments [en|cn|ko]      default: en
#
# Segmentation lives HERE and only here: film/build.sh calls this script for its step 3,
# so the boundaries have one implementation. That matters because the boundaries are not
# the same three lists — the scene-2 half is derived from each language's own shot
# durations, which differ per cut, and the scene-3 half is the 5 s grid from 30.000 s.
#
# Why a separate command exists at all: before 2026-11-26 the only way to produce these
# was to rebuild the master, so nobody regenerated them, they vanished from
# 07_masters/, and aiv-verify reported a film cut as unverified for a reason that had
# nothing to do with the picture. They are a delivery and review aid, not part of the
# master, and cutting them must not touch the master.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"
case "$cut" in
  en) MASTER=../07_masters/take-her-home-en.mp4; SHOTS="../../scene 2/shots.txt";    SEG=../07_masters/segments-en ;;
  cn) MASTER=../07_masters/take-her-home-cn.mp4; SHOTS="../../scene 2/shots-cn.txt"; SEG=../07_masters/segments-cn ;;
  ko) MASTER=../07_masters/take-her-home-ko.mp4; SHOTS="../../scene 2/shots-ko.txt"; SEG=../07_masters/segments-ko ;;
  *)  echo "usage: $0 [en|cn|ko]" >&2; exit 2 ;;
esac

[ -f "$MASTER" ] || { echo "missing master: $MASTER — build the cut first (aiv-film $cut)" >&2; exit 1; }
[ -f "$SHOTS" ]  || { echo "missing shot list: $SHOTS — the scene-2 boundaries come from it" >&2; exit 1; }

A_LEN=30.000      # movement I is exactly 30 s in every cut
S_RUN=12          # movement II is 12 × 5 s
S_LEN=5.000

names=(cab run struggle bin hit shout hug
       alley door backseat driving arrival stoop door-1b tea decline hallway wave close)

# boundaries: 0, then the running end of each scene-2 shot capped at 30, then 30 + 5k
bounds=(0)
acc=0
while read -r f; do
  d="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "../../scene 2/$f")"
  acc="$(python3 -c "print(f'{min(float($acc) + float('$d'), float($A_LEN)):.3f}')")"
  bounds+=("$acc")
done < <(grep -o "file '[^']*'" "$SHOTS" | sed "s/file '//; s/'\$//")
for k in $(seq 1 "$S_RUN"); do
  bounds+=("$(python3 -c "print(f'{float($A_LEN) + $k * float($S_LEN):.3f}')")")
done

if [ "${#bounds[@]}" -ne "$(( ${#names[@]} + 1 ))" ]; then
  echo "boundary count ${#bounds[@]} does not match ${#names[@]} segments + 1" >&2
  echo "  scene-2 shot list gave $(( ${#bounds[@]} - S_RUN - 1 )) boundaries; expected 7" >&2
  exit 1
fi

mkdir -p "$SEG"
rm -f "$SEG"/*.mp4

i=0
while [ "$i" -lt "${#names[@]}" ]; do
  start=${bounds[$i]}
  end=${bounds[$((i + 1))]}
  num=$(printf "%02d" $((i + 1)))
  out="$SEG/$num-${names[$i]}.mp4"
  dur="$(python3 -c "print(f'{float($end)-float($start):.3f}')")"
  ffmpeg -v error -y -ss "$start" -to "$end" -i "$MASTER" \
    -vf "setpts=PTS-STARTPTS" -af "atrim=0:$dur,asetpts=PTS-STARTPTS" \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k "$out"
  i=$((i + 1))
done

# verify what was written rather than trusting ffmpeg's exit code
bad=0
n=0
for s in "$SEG"/*.mp4; do
  [ -f "$s" ] || continue
  n=$((n + 1))
  fr="$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$s")"
  d="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s")"
  printf "  %-34s %6.3f s %5s fr\n" "$(basename "$s")" "$d" "$fr"
  if [ "${fr:-0}" -le 0 ]; then
    echo "  EMPTY SEGMENT: $s" >&2
    bad=$((bad + 1))
  fi
done

echo "segments: $n in $SEG ($cut)"
if [ "$n" -ne "${#names[@]}" ] || [ "$bad" -gt 0 ]; then
  echo "expected ${#names[@]} non-empty segments, got $n ($bad empty)" >&2
  exit 1
fi
