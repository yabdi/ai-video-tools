#!/usr/bin/env bash
# Bake the micro-drama credits (title + THE END) around the finished film.
#
#   aiv-film-credits en    -> ../07_masters/most-mornings-credits-en.mp4
#
# Prepends a 3 s series card (build.conf `series=`) and appends the end card, both silent,
# clean serif over black. The picture is untouched — this only wraps it, so re-run it
# after any re-master of the film (e.g. once the scene-5 fixes land).
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
SERIES="$(aiv_series_name)"; SERIES_UP="${SERIES^^}"

cut="${1:-en}"
case "$cut" in
  en) film="../07_masters/most-mornings-180s-en.mp4"
      out="../07_masters/most-mornings-credits-en.mp4" ;;
  *) echo "usage: $0 [en]" >&2; exit 2 ;;
esac
[ -f "$film" ] || { echo "missing $film" >&2; exit 1; }

SERIF=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf
TMP=parts/credits
mkdir -p "$TMP"

card() { # $1 text, $2 out
  ffmpeg -v error -y -f lavfi -i "color=c=black:s=1280x720:r=30:d=3" \
    -vf "drawtext=fontfile=$SERIF:text='$1':fontsize=84:fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2,fade=t=in:st=0:d=0.5,fade=t=out:st=2.5:d=0.5" \
    -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p -t 3 "$2"
}

# --- 1. title cards (video only) ------------------------------------------------
card "$SERIES_UP" "$TMP/opening-v.mp4"
card "THE END"       "$TMP/closing-v.mp4"

# --- 2. re-wrap all three to identical streams (cards get silent audio) ---------
wrap() { # $1 in, $2 out, $3 len, $4 silent(1/0)
  local in="$1" out="$2" len="$3" silent="$4"
  if [ "$silent" = 1 ]; then
    ffmpeg -v error -y -i "$in" -f lavfi -i "anullsrc=r=48000:cl=stereo" \
      -vf "fps=30,setpts=PTS-STARTPTS" \
      -af "atrim=0:$len,asetpts=PTS-STARTPTS" \
      -t "$len" -r 30 -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
      -c:a aac -b:a 192k -ar 48000 -ac 2 "$out"
  else
    ffmpeg -v error -y -i "$in" \
      -vf "fps=30,scale=1280:720,setpts=PTS-STARTPTS" \
      -af "aresample=48000,atrim=0:$len,asetpts=PTS-STARTPTS" \
      -t "$len" -r 30 -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
      -c:a aac -b:a 192k -ar 48000 -ac 2 "$out"
  fi
}
wrap "$TMP/opening-v.mp4" "$TMP/w-op.mp4" 3 1
wrap "$film"              "$TMP/w-film.mp4" 185 0
wrap "$TMP/closing-v.mp4" "$TMP/w-cl.mp4" 3 1

# --- 3. concat (streams are identical, so a stream copy is safe) ----------------
printf "file '%s'\nfile '%s'\nfile '%s'\n" "w-op.mp4" "w-film.mp4" "w-cl.mp4" > "$TMP/list.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$out"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$out"
echo "credits master: $out"
