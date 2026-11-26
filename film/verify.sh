#!/usr/bin/env bash
# Verify a film cut before it is called done.
#
#   aiv-verify [en|cn|ko|ko-en]     (default: ko-en)
#
# probe -> decode -> loudness -> frame count -> 0.25 s sheet across the scene join ->
# ASR pass in the cut's language. Writes logs/verify-<cut>.txt and frames/.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

cut="${1:-ko-en}"
case "$cut" in
  en)    f="../07_masters/take-her-home-en.mp4";    lang=en ;;
  cn)    f="../07_masters/take-her-home-cn.mp4";    lang=zh ;;
  ko)    f="../07_masters/take-her-home-ko.mp4";    lang=ko ;;
  ko-en) f="../07_masters/take-her-home-ko-en.mp4"; lang=ko ;;
  *) echo "usage: $0 [en|cn|ko|ko-en]" >&2; exit 2 ;;
esac
[ -f "$f" ] || { echo "missing $f" >&2; exit 1; }

mkdir -p logs frames
out="logs/verify-$cut.txt"
: > "$out"

say() { echo "$@" | tee -a "$out"; }

say "== $f"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate,sample_rate,channels \
  -of default=nw=1 "$f" | tee -a "$out"

say "-- decode"
if ffmpeg -v error -i "$f" -f null - 2>>"$out"; then say "decode OK"; else say "DECODE FAILED"; fi

say "-- frames"
say "$(ffprobe -v error -count_frames -select_streams v:0 \
  -show_entries stream=nb_read_frames -of csv=p=0 "$f") video frames"

say "-- loudness"
ffmpeg -hide_banner -i "$f" -vn -af ebur128=peak=true -f null - 2>&1 \
  | awk '/Integrated loudness/{f=1} f' | grep -E "I:|Peak:" | tee -a "$out"

say "-- scene join (29.2 - 30.8 s, 0.25 s steps)"
ffmpeg -v error -y -ss 29.2 -i "$f" -t 1.6 -vf "fps=4,scale=480:-2,tile=4x2" \
  -frames:v 1 "frames/$cut-junction.jpg"
say "  frames/$cut-junction.jpg"

say "-- ASR ($lang, no VAD)"
asr "$f" --language "$lang" --no-vad --json "logs/asr-$cut.json" -q >/dev/null 2>&1 || true
python3 - "logs/asr-$cut.json" <<'PY' | tee -a "$out"
import json, sys
try:
    segs = json.load(open(sys.argv[1]))["segments"]
except Exception as e:
    print("  asr json missing:", e); raise SystemExit
n = 0
for s in segs:
    if s.get("avg_logprob", 0) > -0.6 and s.get("no_speech_prob", 0) < 0.6:
        print("  %6.2f-%6.2f  %s" % (s["start"], s["end"], s["text"].strip()))
        n += 1
print("  %d confident segments" % n)
PY

say "-- segments"
segdir=$([ "$cut" = ko-en ] && echo ../07_masters/segments-ko || echo "../07_masters/segments-$cut")
for s in "$segdir"/*.mp4; do
  printf "  %-34s %s s %s fr\n" "$s" \
    "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s")" \
    "$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$s")" \
    | tee -a "$out"
done

say "written: $out"
