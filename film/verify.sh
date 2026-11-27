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
# Exit code alone is not proof: ffmpeg returns 0 on damaged media it managed to skip.
# With -v error a clean decode writes nothing, so require exit 0 AND no diagnostics.
decode_ok=1
dec_rc=0
dec="$(ffmpeg -v error -i "$f" -f null - 2>&1)" || dec_rc=$?
if [ "$dec_rc" -eq 0 ] && [ -z "$dec" ]; then
  say "decode OK"
else
  decode_ok=0
  say "DECODE FAILED (exit $dec_rc$([ -n "$dec" ] && echo ', diagnostics follow'))"
  if [ -n "$dec" ]; then
    printf '%s\n' "$dec" | tee -a "$out"
  fi
fi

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
# Delete any previous transcript first: parsing a stale JSON from an earlier run is
# exactly how a failed ASR pass can look verified. This was `asr … || true` until
# 2026-11-26, which hid the failure completely.
rm -f "logs/asr-$cut.json"
asr_ok=1
if ! asr "$f" --language "$lang" --no-vad --json "logs/asr-$cut.json" -q >"logs/asr-$cut.err" 2>&1; then
  asr_ok=0
  say "ASR FAILED — see logs/asr-$cut.err; nothing below this line is a verified transcript"
fi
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
# A missing or empty segments directory used to pass silently: the glob did not expand,
# the command substitutions inside printf returned nothing, and printf still exited 0.
segdir=$([ "$cut" = ko-en ] && echo ../07_masters/segments-ko || echo "../07_masters/segments-$cut")
segments_ok=1
if [ ! -d "$segdir" ]; then
  segments_ok=0
  say "SEGMENTS MISSING: $segdir — the review segments are not on disk (regenerate them)"
else
  nseg=0
  for s in "$segdir"/*.mp4; do
    [ -f "$s" ] || continue
    nseg=$((nseg + 1))
    printf "  %-34s %s s %s fr\n" "$s" \
      "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s")" \
      "$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$s")" \
      | tee -a "$out"
  done
  if [ "$nseg" -eq 0 ]; then
    segments_ok=0
    say "SEGMENTS EMPTY: $segdir holds no .mp4"
  fi
fi

say "written: $out"

status=0
if [ "$decode_ok" != 1 ]; then
  echo "aiv-verify: DECODE FAILED for '$cut' — the picture is not clean" >&2
  status=1
fi
if [ "$segments_ok" != 1 ]; then
  echo "aiv-verify: review segments missing for '$cut' — see $out" >&2
  status=1
fi
if [ "$asr_ok" != 1 ]; then
  echo "aiv-verify: ASR failed for '$cut' — see logs/asr-$cut.err" >&2
  echo "the cut was verified for picture, but not for its words" >&2
  status=1
fi
[ "$status" = 0 ] || exit 1
