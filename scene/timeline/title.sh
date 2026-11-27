#!/usr/bin/env bash
# Wrap a scene-6 cut in its episode title card.
#
#   aiv-title en    # final.mp4    -> most-mornings-episode-3-en.mp4
#   aiv-title cn    # final-cn.mp4 -> most-mornings-episode-3-cn.mp4
#
# The series numbers its episodes and does not name them (Film/01_story/micro-drama-notes.md):
# "<series> - Episode 2", where the series name is build.conf `series=`. A 3 s silent
# serif card over black, then the scene, which
# fades to black over its last 1.2 s and holds 2 s of black so the ending cannot be mistaken
# for a stalled stream. Re-run after any re-master of the picture.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
EP="$(aiv_conf episode)"
SERIES="$(aiv_series_name)"; SERIES_UP="${SERIES^^}"
[ -n "$EP" ] || { echo "build.conf has no episode= — nothing to number the card with" >&2; exit 1; }

cut="${1:-en}"
case "$cut" in
  en) src=final.mp4;    out=most-mornings-episode-$EP-en.mp4 ;;
  cn) src=final-cn.mp4; out=most-mornings-episode-$EP-cn.mp4 ;;
  *)  echo "usage: $0 [en|cn]" >&2; exit 2 ;;
esac
[ -f "$src" ] || { echo "missing $src" >&2; exit 1; }

SERIF_B=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf
SERIF=/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf
TMP=parts/title
mkdir -p "$TMP"

# --- 1. the card: series name, a hairline, the episode number ----------------
ffmpeg -v error -y -f lavfi -i "color=c=black:s=1280x720:r=30:d=3" \
  -vf "drawtext=fontfile=$SERIF_B:text="$SERIES_UP":fontsize=76:fontcolor=white:x=(w-text_w)/2:y=290,\
drawbox=x=560:y=392:w=160:h=1:color=white@0.55:t=fill,\
drawtext=fontfile=$SERIF:text='E P I S O D E  $EP':fontsize=34:fontcolor=white@0.92:x=(w-text_w)/2:y=420,\
fade=t=in:st=0:d=0.6,fade=t=out:st=2.4:d=0.6" \
  -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p -t 3 "$TMP/card-v.mp4"

# --- 2. re-wrap the card and the picture to identical streams ----------------
wrap() { # $1 in, $2 out, $3 len
  ffmpeg -v error -y -i "$1" -f lavfi -i "anullsrc=r=48000:cl=stereo" \
    -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setpts=PTS-STARTPTS" \
    -af "atrim=0:$3,asetpts=PTS-STARTPTS" \
    -t "$3" -r 30 -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest "$2"
}
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$src")
FADE=1.2                     # picture and sound fade together over the last 1.2 s
TAIL=2.0                     # then this much black, so the end reads as an end
FADE_ST=$(python3 -c "print(max(0.0, $DUR - $FADE))")

# --- 2b. the film, fading to black on its last frame ------------------------
ffmpeg -v error -y -i "$src" -f lavfi -i "anullsrc=r=48000:cl=stereo" \
  -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setpts=PTS-STARTPTS,fade=t=out:st=$FADE_ST:d=$FADE" \
  -af "atrim=0:$DUR,asetpts=PTS-STARTPTS,afade=t=out:st=$FADE_ST:d=$FADE" \
  -t "$DUR" -r 30 -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest "$TMP/w-film.mp4"

# --- 2c. the tail: silent black -------------------------------------------
ffmpeg -v error -y -f lavfi -i "color=c=black:s=1280x720:r=30:d=$TAIL" \
  -f lavfi -i "anullsrc=r=48000:cl=stereo" -t "$TAIL" -r 30 \
  -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest "$TMP/end-v.mp4"

wrap "$TMP/card-v.mp4" "$TMP/w-card.mp4" 3

# --- 3. concat (identical streams, so a stream copy is safe) ----------------
printf "file '%s'\nfile '%s'\nfile '%s'\n" "w-card.mp4" "w-film.mp4" "end-v.mp4" > "$TMP/list.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$out"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$out"
echo "episode master: $out  (title: $SERIES - Episode $EP, $cut)"
