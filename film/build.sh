#!/usr/bin/env bash
# Join a film's movements into one cut per language. The film's shape is DATA — the
# manifest in this folder says how many movements there are, which files they are, how
# long each is, where the cut goes and where its segments go.
#
#   aiv-build [en|cn|ko]                       film.conf      (the default cut)
#   AIV_FILM_CONF=film-180.conf aiv-build      film-180.conf  (the 3:05 cut)
#
# Each movement is re-wrapped to identical streams (1280x720 / 30 fps / 48 kHz) — sources
# disagree on sample rate — then concatenated with a 30 ms fade either side of every join
# so a cut cannot click. The movements were mixed to ~-14 LUFS already, so the film is
# mastered as ONE programme with a static gain (not loudnorm, which pumps a multi-cue
# score), then the review segments are cut at the real boundaries by film/segments.sh.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-en}"
CONF="${AIV_FILM_CONF:-film.conf}"

[ -f "$CONF" ] || { echo "missing $CONF — this folder has no film manifest" >&2; exit 1; }
conf_get() { sed -n "s/^$1=[[:space:]]*//p" "$CONF" | head -1; }
LEN1="$(conf_get len1)"; [ -n "$LEN1" ] || { echo "$CONF needs len1=" >&2; exit 1; }

# one row per cut: cut, master, segment dir, boundary shots, movements ("path|len;path|len")
row="$(awk -F'\t' -v c="$cut" '$1 == c' "$CONF" | head -1)"
[ -n "$row" ] || { echo "cut '$cut' is not in $CONF" >&2; exit 1; }
IFS=$'\t' read -r _ out segs SHOTS MOVEMENTS <<< "$row"

IFS=';' read -ra parts_of <<< "$MOVEMENTS"
[ "${#parts_of[@]}" -gt 0 ] || { echo "$CONF: cut '$cut' lists no movements" >&2; exit 1; }
TOTAL=0
for m in "${parts_of[@]}"; do
  src="${m%|*}"; len="${m##*|}"
  [ -f "$src" ] || { echo "missing $src — build that cut in its scene first" >&2; exit 1; }
  TOTAL="$(python3 -c "print(f'{float($TOTAL) + float($len):.3f}')")"
done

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
: > "parts/list-$n.txt"
i=0
for m in "${parts_of[@]}"; do
  src="${m%|*}"; len="${m##*|}"
  i=$((i + 1))
  wrap "$src" "parts/M$i-$n.mp4" "$len"
  printf "file 'M%s-%s.mp4'\n" "$i" "$n" >> "parts/list-$n.txt"
done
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
# One implementation, in film/segments.sh, shared with `aiv-film-segments <cut>` — so the
# segments can be regenerated from the finished master without rebuilding it. Before
# 2026-11-26 this block was inline, which meant the only way to make segments was to
# rebuild the film; they therefore went missing from 07_masters/ and aiv-verify reported
# every film cut as unverified for a reason unrelated to the picture.
if [ "$cut" = en ]; then
  "$AIV_REPO/film/segments.sh" "$n"
else
  echo "segments: skipped — English-only; the $cut cut ships a caption text file"
fi

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$out"
