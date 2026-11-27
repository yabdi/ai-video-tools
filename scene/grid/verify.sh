#!/usr/bin/env bash
# Verify every clip listed in shots.txt: probe, clean decode, loudness, a 0.25 s
# frame sheet, and an ASR pass.
#
# Verification is not advisory. A clip whose decode, loudness or transcript cannot be
# measured is named in the report and the run exits 1. Everything here used to end in
# `|| true`, which turned a broken clip into a clean report — and the gain table
# (aiv-levels) and the duck windows (mkmix) read these logs, so a silent failure in
# verification becomes a wrong mix later.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

mkdir -p logs samples/frames
: > logs/verify.txt
decode_failed=(); loud_missing=(); transcribed=(); wordless=(); asr_failed=()
clips=0

for f in $(grep -o "file '[^']*'" shots.txt | sed "s/file '//; s/'$//"); do
  b=$(basename "$f" .mp4)
  clips=$((clips + 1))
  {
    echo "===== $b"
    ffprobe -v error -show_entries format=duration \
      -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate \
      -of default=nw=1 "$f"
  } | tee -a logs/verify.txt

  # Decode: an exit code alone is NOT proof of a clean decode — ffmpeg returns 0 on
  # badly damaged media because it skips the corrupt packets (measured 2026-11-26: a
  # 40 %-truncated clip printed "Invalid NAL unit size" / "partial file" and still
  # exited 0). With -v error a clean decode writes nothing, so the claim needs both:
  # exit 0 AND no diagnostics.
  rc=0
  dec="$(ffmpeg -v error -i "$f" -f null - 2>&1)" || rc=$?
  if [ "$rc" -eq 0 ] && [ -z "$dec" ]; then
    echo "-- decode: clean" | tee -a logs/verify.txt
  else
    decode_failed+=("$b")
    if [ -n "$dec" ]; then
      echo "-- decode: FAILED (exit $rc, diagnostics follow)" | tee -a logs/verify.txt
      printf '%s\n' "$dec" | tee -a logs/verify.txt
    else
      echo "-- decode: FAILED (exit $rc)" | tee -a logs/verify.txt
    fi
  fi

  # Loudness: ebur128 prints "Integrated loudness" for any clip that has audio, so no
  # measure means no audio stream or a dead filter. Both are gaps, not zeros.
  if lufs="$(ffmpeg -hide_banner -i "$f" -vn -af ebur128=peak=true -f null - 2>&1 \
             | grep -A4 "Integrated loudness")"; then
    printf -- '-- loudness:\n%s\n' "$lufs" | tee -a logs/verify.txt
  else
    loud_missing+=("$b")
    echo "-- loudness: NO MEASUREMENT (no audio stream, or ebur128 produced nothing)" \
      | tee -a logs/verify.txt
  fi

  ffmpeg -v error -y -i "$f" -vf "fps=4,scale=480:-1,tile=5x4" \
    -frames:v 1 "samples/frames/sheet-$b.jpg"

  # ASR: the gain table and the duck windows read these logs, so a failure has to be
  # visible and fatal. A wordless beat (scene 5's s6-hug) transcribes to nothing —
  # that is reported, and is not a failure.
  if asr "$f" --language en --no-vad > "logs/asr-$b.txt" 2>&1; then
    if grep -q 'lp=' "logs/asr-$b.txt"; then
      transcribed+=("$b")
    else
      wordless+=("$b")
      echo "ASR: no speech in $b" | tee -a logs/verify.txt
    fi
  else
    asr_failed+=("$b")
    echo "ASR FAILED: $b — see logs/asr-$b.txt" | tee -a logs/verify.txt
  fi
done

echo "wrote logs/verify.txt and logs/asr-*.txt"
printf 'checks: %d clip(s) — decode %d failed, loudness %d unmeasured, asr %d failed\n' \
  "$clips" "${#decode_failed[@]}" "${#loud_missing[@]}" "${#asr_failed[@]}"
printf 'asr: %d transcribed, %d wordless\n' "${#transcribed[@]}" "${#wordless[@]}"

if [ "${#decode_failed[@]}" -gt 0 ] || [ "${#loud_missing[@]}" -gt 0 ] || [ "${#asr_failed[@]}" -gt 0 ]; then
  [ "${#decode_failed[@]}" -gt 0 ] && echo "decode failed:   ${decode_failed[*]}" >&2
  [ "${#loud_missing[@]}" -gt 0 ] && echo "no loudness:     ${loud_missing[*]}" >&2
  [ "${#asr_failed[@]}" -gt 0 ] && echo "asr failed:      ${asr_failed[*]}" >&2
  echo "these beats are not verified, so a build that uses them is not verified either" >&2
  exit 1
fi
