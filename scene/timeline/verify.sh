#!/usr/bin/env bash
# Verify a timeline-lane cut (scene 6/7): probe -> decode -> loudness -> per-beat frame
# sheet -> join sheet -> ASR (no VAD, then the VAD pass).
#
#   aiv-verify [cut.mp4] [review-dir] [language]
#
# Verification is not advisory. A decode with diagnostics, a missing loudness
# measurement, a missing sheet or a failed ASR pass is reported and the run exits 1.
#
# Until 2026-11-26 this file ran `set -uo pipefail` (no -e) and ended on `| tail -60`,
# so the exit code reflected only the last ASR pass: a broken decode or an ebur128 that
# printed nothing continued silently and the command still reported success.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
F=${1:-final.mp4}
T=${2:-review}
LANGV=${3:-en}   # ASR language: en for the English cut, zh for Mandarin, ko for Korean

[ -f "$F" ] || { echo "no such cut: $F" >&2; exit 1; }
mkdir -p "$T"
fails=0
fail() { echo "VERIFY FAILED: $*" >&2; fails=$((fails + 1)); }

echo "== 1. probe =="
ffprobe -v error -show_entries format=duration,size,bit_rate \
  -show_entries stream=codec_name,width,height,r_frame_rate,sample_rate,channels \
  -of default=nw=1 "$F" || { echo "ffprobe cannot read '$F'" >&2; exit 1; }

echo "== 2. decode =="
# Exit code alone is not proof: ffmpeg returns 0 on damaged media it managed to skip.
dec_rc=0
dec="$(ffmpeg -v error -i "$F" -f null - 2>&1)" || dec_rc=$?
if [ "$dec_rc" -eq 0 ] && [ -z "$dec" ]; then
  echo "clean"
else
  fail "decode (exit $dec_rc${dec:+, diagnostics follow})"
  if [ -n "$dec" ]; then printf '%s\n' "$dec" >&2; fi
fi

echo "== 3. loudness =="
lrc=0
lufs="$(ffmpeg -hide_banner -i "$F" -vn -af ebur128=peak=true -f null - 2>&1 \
        | sed -n '/Summary/,$p')" || lrc=$?
if [ -n "$lufs" ]; then
  printf '%s\n' "$lufs"
else
  fail "loudness — ebur128 printed no Summary (exit $lrc; no audio stream, or the filter died)"
fi

echo "== 4. per-beat sheet (0.25 s) =="
rm -f "$T"/sheet-*.jpg
ffmpeg -v error -y -i "$F" -vf "fps=4,scale=320:-2,tile=8x5" -frames:v 3 "$T/sheet-%02d.jpg" \
  || fail "frame sheet — ffmpeg could not write it"
shopt -s nullglob
sheet_files=( "$T"/sheet-*.jpg )
shopt -u nullglob
if [ "${#sheet_files[@]}" -eq 0 ]; then
  fail "frame sheet — nothing was written"
else
  printf '  %s\n' "${sheet_files[@]}"
fi

echo "== 5. join sheet: last frame of each beat vs first of the next =="
if [ ! -f beats.tsv ]; then
  fail "join sheet — no beats.tsv to cut against"
else
  python3 - "$F" "$T" <<'EOF' || fail "join sheet — see the python error above"
import subprocess, sys, os
f, out = sys.argv[1], sys.argv[2]
rows = [l.split('\t') for l in open('beats.tsv').read().strip().split('\n')]
paths = []
for i, (name, start, dur) in enumerate(rows[:-1]):
    a = f"{out}/A-{i:02d}.jpg"; b = f"{out}/B-{i:02d}.jpg"
    end = float(start) + float(dur) - 0.05
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{end:.3f}","-i",f,"-frames:v","1",
                    "-vf","scale=480:-2",a], check=True)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{float(start)+float(dur)+0.02:.3f}",
                    "-i",f,"-frames:v","1","-vf","scale=480:-2",b], check=True)
    paths.append((a,b))
# build a 2-column contact sheet of pairs
for n in range(0, len(paths), 6):
    chunk = paths[n:n+6]
    args = ["ffmpeg","-v","error","-y"]
    for a,b in chunk: args += ["-i",a,"-i",b]
    filt = "".join(f"[{2*i}:v][{2*i+1}:v]hstack=inputs=2[r{i}];" for i in range(len(chunk)))
    filt += "".join(f"[r{i}]" for i in range(len(chunk)))
    filt += f"vstack=inputs={len(chunk)}[out]"
    args += ["-filter_complex",filt,"-map","[out]",f"{out}/joins-{n//6+1}.jpg"]
    subprocess.run(args, check=True)
print("join sheets:", len(range(0,len(paths),6)))
EOF
fi

echo "== 6. ASR (no VAD, and the VAD pass — a whole-file zh pass hallucinates) =="
if asr "$F" --language "$LANGV" --no-vad >"$T/asr-novad.txt" 2>&1; then
  tail -40 "$T/asr-novad.txt"
else
  fail "asr (no VAD) — see $T/asr-novad.txt"
  if [ -s "$T/asr-novad.txt" ]; then tail -20 "$T/asr-novad.txt" >&2; fi
fi

echo "== 7. ASR with VAD =="
if asr "$F" --language "$LANGV" >"$T/asr-vad.txt" 2>&1; then
  tail -60 "$T/asr-vad.txt"
else
  fail "asr (VAD) — see $T/asr-vad.txt"
  if [ -s "$T/asr-vad.txt" ]; then tail -20 "$T/asr-vad.txt" >&2; fi
fi

if [ "$fails" -gt 0 ]; then
  echo "verify: $fails check(s) FAILED — see $T/" >&2
  exit 1
fi
echo "verify: all checks passed"
