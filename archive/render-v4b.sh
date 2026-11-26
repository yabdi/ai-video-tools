#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py \
  --image samples/building_v1_ref.jpg --image samples/sal_v3_ref.jpg --image samples/woman_v2b_ref.jpg \
  --prompt-file prompts/v4/s9-wave.txt --duration 5 --resolution 720P \
  --out clips/s9-wave-v2.mp4 2>&1 | tee logs/render-s9-wave-v2.log
