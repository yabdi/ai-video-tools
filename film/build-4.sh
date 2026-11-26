#!/usr/bin/env bash
# Join the four movements into the 3:00 film, one cut per language.
#
#   aiv-film            English  -> ../07_masters/most-mornings-180s-en.mp4
#   aiv-film cn         Mandarin
#   aiv-film ko         Korean
#
#   I  the alley     scene 2  30.000 s   7 beats
#   II take her home scene 3  60.000 s  12 beats
#   III most mornings scene 4 60.000 s  12 beats
#   IV the book      scene 5  35.000 s   7 beats
#                             ---------
#                             185.000 s = 3:05, 38 beats, 5550 frames
#
# Each movement is re-wrapped to identical streams (scene 2 is 44.1 kHz, the rest 48),
# concatenated with a 30 ms fade at each side of every join so a cut cannot click, then
# mastered as ONE programme with a static gain + limiter (not loudnorm, which pumps a
# multi-cue score). Segments are cut at the REAL boundaries: scene 2's measured shot
# lengths, then the 5 s grid for II–IV.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"
case "$cut" in
  en) a="../../scene 2/final.mp4";    b="../../scene 3/final.mp4"
      c="../../scene 4/final.mp4";    d="../../scene 5/final.mp4"
      out="../07_masters/most-mornings-180s-en.mp4"; segs="../07_masters/segments-180s-en" ;;
  cn) a="../../scene 2/final-cn.mp4"; b="../../scene 3/final-cn.mp4"
      c="../../scene 4/final-cn.mp4"; d="../../scene 5/final-cn.mp4"
      out="../07_masters/most-mornings-180s-cn.mp4"; segs="../07_masters/segments-180s-cn" ;;
  ko) a="../../scene 2/final-ko.mp4"; b="../../scene 3/final-ko.mp4"
      c="../../scene 4/final-ko.mp4"; d="../../scene 5/final-ko.mp4"
      out="../07_masters/most-mornings-180s-ko.mp4"; segs="../07_masters/segments-180s-ko" ;;
  *)  echo "usage: $0 [en|cn|ko]" >&2; exit 2 ;;
esac

for f in "$a" "$b" "$c" "$d"; do
  [ -f "$f" ] || { echo "missing $f — build that movement first" >&2; exit 1; }
done

L1=30.000; L2=60.000; L3=60.000; L4=35.000
TOTAL=185.000
TARGET_I=-14.0

mkdir -p parts logs
n=$cut

# ---- 1. re-wrap every movement to identical streams and exact lengths ---------
wrap() { # $1 in, $2 out, $3 len
  local in="$1" out="$2" len="$3" fout
  fout=$(python3 -c "print(f'{float($len)-0.03:.3f}')")
  ffmpeg -v error -y -i "$in" \
    -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setpts=PTS-STARTPTS" \
    -af "aresample=48000,apad=pad_dur=0.5,atrim=0:${len},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.03,afade=t=out:st=${fout}:d=0.03" \
    -t "$len" -r 30 \
    -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 "$out"
}
wrap "$a" "parts/m1-$n.mp4" "$L1"
wrap "$b" "parts/m2-$n.mp4" "$L2"
wrap "$c" "parts/m3-$n.mp4" "$L3"
wrap "$d" "parts/m4-$n.mp4" "$L4"
printf "file 'm1-%s.mp4'\nfile 'm2-%s.mp4'\nfile 'm3-%s.mp4'\nfile 'm4-%s.mp4'\n" "$n" "$n" "$n" "$n" > "parts/list4-$n.txt"
ffmpeg -v error -y -f concat -safe 0 -i "parts/list4-$n.txt" -c copy "parts/joined4-$n.mp4"

# ---- 2. master the programme ---------------------------------------------------
read -r gain peak < <(python3 - "$TARGET_I" "parts/joined4-$n.mp4" <<'PY'
import re, subprocess, sys
target, path = float(sys.argv[1]), sys.argv[2]
gain = 0.0
for attempt in range(5):
    cmd = ["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af"]
    af = (f"volume={gain:.2f}dB,alimiter=limit=0.79:level=false,ebur128=peak=true"
          if attempt else "ebur128=peak=true")
    cmd += [af, "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    integrated = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", out)[-1])
    print(f"  [{attempt}] I={integrated:.2f} LUFS  peak={peak:.2f} dBFS  gain={gain:.2f}dB",
          file=sys.stderr)
    if abs(integrated - target) <= 0.15 and peak <= -1.0:
        break
    if peak > -1.0:
        gain -= (peak + 1.0) + 0.15
    else:
        gain += target - integrated
print(f"{gain:.3f} {peak:.3f}")
PY
)
echo "master gain: ${gain} dB (measured peak ${peak} dBFS)"

ffmpeg -v error -y -i "parts/joined4-$n.mp4" \
  -af "volume=${gain}dB,alimiter=limit=0.79:level=false,aresample=48000" \
  -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -t "$TOTAL" "$out"

# ---- 3. segments at the real boundaries ----------------------------------------
names=(cab run struggle bin hit shout hug
       alley door backseat driving arrival stoop door-1b tea decline hallway wave close
       diner page enter order lid sees cross ask sit names thanks talk
       clock go ask why gift hug smile)
# (38 names: 7 + 12 + 12 + 7)

bounds=(0)
acc=0
slist="../../scene 2/shots$( [ "$n" = en ] && echo '' || echo "-$n" ).txt"
while read -r f; do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "../../scene 2/$f")
  acc=$(python3 -c "print(f'{min(float($acc) + float($d), float($L1)):.3f}')")
  bounds+=("$acc")
done < <(grep -o "file '[^']*'" "$slist" | sed "s/file '//; s/'$//")
for k in $(seq 1 12); do bounds+=("$(python3 -c "print(f'{30.0 + $k * 5:.3f}')")"); done
for k in $(seq 1 12); do bounds+=("$(python3 -c "print(f'{90.0 + $k * 5:.3f}')")"); done
for k in $(seq 1 7);  do bounds+=("$(python3 -c "print(f'{150.0 + $k * 5:.3f}')")"); done

mkdir -p "$segs"
for i in $(seq 0 $(( ${#names[@]} - 1 ))); do
  start=${bounds[$i]}
  end=${bounds[$((i + 1))]}
  num=$(printf "%02d" $((i + 1)))
  ffmpeg -v error -y -ss "$start" -to "$end" -i "$out" \
    -vf "setpts=PTS-STARTPTS" -af "atrim=0:$(python3 -c "print(f'{float($end)-float($start):.3f}')"),asetpts=PTS-STARTPTS" \
    -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k "$segs/${num}-${names[$i]}.mp4"
done

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$out"
echo "segments: $(ls "$segs"/*.mp4 | wc -l)"
