#!/usr/bin/env bash
# Cut the review segments for one cut, from the cut's existing master.
#
#   aiv-film-segments [en|cn|ko]        default: en
#   AIV_FILM_CONF=film-180.conf aiv-film-segments en     # the 3-minute cut
#
# Everything about the film's shape comes from the manifest in the project folder
# (film.conf by default): the segment names, the first movement's length, the grid step,
# and where movement 1's shot list is. The repo holds no part of it.
#
# Boundaries are not one list: the first movement is cut at its own measured shot ends
# (capped at len1), and every movement after it is a fixed grid starting at len1. Each
# language's first movement has different shot lengths, which is why the shot list is
# per-cut and the names are not.
#
# Why a separate command exists: before 2026-11-26 the only way to produce segments was to
# rebuild the master, so nobody regenerated them, they vanished from 07_masters/, and
# aiv-verify failed a film cut for a reason that had nothing to do with the picture. They
# are a delivery and review aid, not part of the master.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"

# Segments are English-only (policy 2026-11-27). A localised cut still gets built and
# mastered, but it ships a caption text file instead of a review set: nobody was watching
# the cn/ko segments, and each set is ~39 MB of derived media that regenerates in seconds.
case "$cut" in
  en) ;;
  *) echo "$0: segments are English-only — '$cut' ships a caption file instead" >&2; exit 2 ;;
esac

CONF="${AIV_FILM_CONF:-film.conf}"

[ -f "$CONF" ] || { echo "missing $CONF — this folder has no film manifest" >&2; exit 1; }

# keys: len1, grid_len, names
conf_get() { sed -n "s/^$1=[[:space:]]*//p" "$CONF" | head -1; }
LEN1="$(conf_get len1)"; GRID="$(conf_get grid_len)"; NAMES_FILE="$(conf_get names)"
[ -n "$LEN1" ] && [ -n "$GRID" ] && [ -n "$NAMES_FILE" ] ||
  { echo "$CONF needs len1=, grid_len= and names=" >&2; exit 1; }
[ -f "$NAMES_FILE" ] || { echo "missing segment names: $NAMES_FILE" >&2; exit 1; }

# the one table row for this cut: cut, master, segment dir, boundary shots, movements
row="$(awk -F'\t' -v c="$cut" '$1 == c' "$CONF" | head -1)"
[ -n "$row" ] || { echo "cut '$cut' is not in $CONF" >&2; exit 1; }
IFS=$'\t' read -r _ MASTER SEG SHOTS _MOVEMENTS <<< "$row"

[ -f "$MASTER" ] || { echo "missing master: $MASTER — build the cut first" >&2; exit 1; }
[ -f "$SHOTS" ]  || { echo "missing shot list: $SHOTS — movement 1's boundaries come from it" >&2; exit 1; }

mapfile -t names < "$NAMES_FILE"
[ "${#names[@]}" -gt 0 ] || { echo "$NAMES_FILE is empty" >&2; exit 1; }

# boundaries: 0, then movement 1's running shot ends capped at len1, then len1 + k*grid
bounds=(0)
acc=0
while read -r f; do
  d="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$(dirname "$SHOTS")/$f")"
  acc="$(python3 -c "print(f'{min(float($acc) + float('$d'), float($LEN1)):.3f}')")"
  bounds+=("$acc")
done < <(grep -o "file '[^']*'" "$SHOTS" | sed "s/file '//; s/'\$//")
m1="$((${#bounds[@]} - 1))"          # how many segments movement 1 accounts for
for k in $(seq 1 $(( ${#names[@]} - m1 ))); do
  bounds+=("$(python3 -c "print(f'{float($LEN1) + $k * float($GRID):.3f}')")")
done

if [ "${#bounds[@]}" -ne "$(( ${#names[@]} + 1 ))" ]; then
  echo "boundary count ${#bounds[@]} does not match ${#names[@]} segments + 1" >&2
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

echo "segments: $n in $SEG ($cut, $CONF)"
if [ "$n" -ne "${#names[@]}" ] || [ "$bad" -gt 0 ]; then
  echo "expected ${#names[@]} non-empty segments, got $n ($bad empty)" >&2
  exit 1
fi
