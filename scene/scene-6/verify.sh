#!/usr/bin/env bash
# Verify scene 6: probe -> decode -> loudness -> per-beat frame sheet -> join sheet -> ASR.
set -uo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project
F=${1:-final.mp4}
T=${2:-review}
LANGV=${3:-en}   # ASR language: en for the English cut, zh for Mandarin, ko for Korean
mkdir -p "$T"

echo "== 1. probe =="
ffprobe -v error -show_entries format=duration,size,bit_rate \
  -show_entries stream=codec_name,width,height,r_frame_rate,sample_rate,channels \
  -of default=nw=1 "$F"

echo "== 2. decode =="
ffmpeg -v error -i "$F" -f null - && echo "clean"

echo "== 3. loudness =="
ffmpeg -hide_banner -i "$F" -vn -af ebur128=peak=true -f null - 2>&1 \
  | sed -n '/Summary/,$p'

echo "== 4. per-beat sheet (0.25 s) =="
ffmpeg -v error -y -i "$F" -vf "fps=4,scale=320:-2,tile=8x5" -frames:v 3 "$T/sheet-%02d.jpg"
ls "$T"/sheet-*.jpg

echo "== 5. join sheet: last frame of each beat vs first of the next =="
python3 - "$F" "$T" <<'EOF'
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

echo "== 6. ASR (no VAD, and the VAD pass — a whole-file zh pass hallucinates) =="
asr "$F" --language "$LANGV" --no-vad 2>&1 | tail -40
echo "== 7. ASR with VAD =="
asr "$F" --language "$LANGV" 2>&1 | tail -60
