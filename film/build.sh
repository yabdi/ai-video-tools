#!/usr/bin/env bash
# Join scene 2 (30 s) and scene 3 (60 s) into one 90 s film, one cut per language.
#
#   aiv-build            English  -> ../07_masters/take-her-home-en.mp4,  ../07_masters/segments-en/
#   aiv-build cn         Mandarin -> ../07_masters/take-her-home-cn.mp4,  ../07_masters/segments-cn/
#   aiv-build ko         Korean   -> ../07_masters/take-her-home-ko.mp4,  ../07_masters/segments-ko/
#
# Both scenes were shot as one continuous story: scene 3 picks up seconds after the
# scene-2 hug. So the join is a hard cut at 30.000 s — no dissolve — and both parts
# are re-wrapped to the same 1280x720 / 30 fps / 48 kHz streams before concat.
#
# The two scene masters were each already mixed to ~-14 LUFS, so the film is mastered
# as one programme: a single static gain to -14.0 LUFS integrated, limiter for true
# peak, then the review segments are cut at the REAL shot boundaries (7 scene-2
# boundaries + 12 five-second scene-3 boundaries).
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"
case "$cut" in
  en) a="../../scene 2/final.mp4";    b="../../scene 3/final.mp4";    out="../07_masters/take-her-home-en.mp4"; segs="../07_masters/segments-en" ;;
  cn) a="../../scene 2/final-cn.mp4"; b="../../scene 3/final-cn.mp4"; out="../07_masters/take-her-home-cn.mp4"; segs="../07_masters/segments-cn" ;;
  ko) a="../../scene 2/final-ko.mp4"; b="../../scene 3/final-ko.mp4"; out="../07_masters/take-her-home-ko.mp4"; segs="../07_masters/segments-ko" ;;
  *)  echo "usage: $0 [en|cn|ko]" >&2; exit 2 ;;
esac
for f in "$a" "$b"; do
  [ -f "$f" ] || { echo "missing $f — build that cut in its scene first" >&2; exit 1; }
done

A_LEN=30.000
B_LEN=60.000
TOTAL=90.000
TARGET_I=-14.0
TPK_LIMIT=-1.0

mkdir -p parts "$segs" logs
n=$(printf "%s" "$cut")

# ---- 1. re-wrap each master to identical streams, exactly 30.000 / 60.000 -----
# (scene 2 is 44.1 kHz, scene 3 is 48 kHz; concat needs matching audio. A 30 ms edge
#  fade each side of the join kills the click without touching a single word: the
#  scene-2 hug line ends at 29.66 s.)
wrap() { # $1 in, $2 out, $3 len
  local in="$1" out="$2" len="$3"
  local fout
  fout=$(python3 -c "print(f'{float($len)-0.03:.3f}')")
  ffmpeg -v error -y -i "$in" \
    -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setpts=PTS-STARTPTS" \
    -af "aresample=48000,apad=pad_dur=0.5,atrim=0:${len},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.03,afade=t=out:st=${fout}:d=0.03" \
    -t "$len" -r 30 \
    -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 "$out"
}
wrap "$a" "parts/A-$n.mp4" "$A_LEN"
wrap "$b" "parts/B-$n.mp4" "$B_LEN"
printf "file 'A-%s.mp4'\nfile 'B-%s.mp4'\n" "$n" "$n" > "parts/list-$n.txt"
ffmpeg -v error -y -f concat -safe 0 -i "parts/list-$n.txt" -c copy "parts/joined-$n.mp4"

# ---- 2. master the film to -14.0 LUFS integrated, true peak <= -1 dBTP ---------
# Static gain (not loudnorm): the two mixes are already balanced, only the programme
# level moves. Repeat with a corrected gain until both targets hold.
read -r gain peak < <(python3 - "$TARGET_I" "parts/joined-$n.mp4" <<'PY'
import re, subprocess, sys
target, path = float(sys.argv[1]), sys.argv[2]
gain = 0.0
for attempt in range(4):
    cmd = ["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af"]
    af = (f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false,ebur128=peak=true"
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
        gain -= (peak + 1.0) + 0.15   # pull the peak down first
    else:
        gain += target - integrated   # then aim the integrated level
print(f"{gain:.3f} {peak:.3f}")
PY
)
echo "master gain: ${gain} dB (measured peak ${peak} dBFS)"

ffmpeg -v error -y -i "parts/joined-$n.mp4" \
  -af "volume=${gain}dB,alimiter=limit=0.84:level=false" \
  -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -t "$TOTAL" "$out"

# ---- 3. review segments at the real shot boundaries ---------------------------
# scene 2: 4.04 / 8.08 / 12.08 / 15.08 / 20.12 / 25.16 / 30.00 (trimmed to 30 s)
# scene 3: 30 + 5k, k = 1..12
names=(cab run struggle bin hit shout hug
       alley door backseat driving arrival stoop door-1b tea decline hallway wave close)
bounds=(0)
acc=0
slist="../../scene 2/shots$( [ "$n" = en ] && echo '' || echo "-$n" ).txt"
while read -r f; do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "../../scene 2/$f")
  acc=$(python3 -c "print(f'{min(float($acc) + float($d), float($A_LEN)):.3f}')")
  bounds+=("$acc")
done < <(grep -o "file '[^']*'" "$slist" | sed "s/file '//; s/'$//")
for k in $(seq 1 12); do
  bounds+=("$(python3 -c "print(f'{float($A_LEN) + $k * 5:.3f}')")")
done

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
for s in "$segs"/*.mp4; do
  printf "%-28s %s s %s fr\n" "$s" \
    "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s")" \
    "$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$s")"
done
