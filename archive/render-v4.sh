#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHONUNBUFFERED=1 ../.venv/bin/python ../make_video_qwen.py \
  --image samples/cab_v1_ref.jpg --image samples/sal_v3_ref.jpg --image samples/woman_v2b_ref.jpg \
  --prompt-file prompts/v4/s2-door.txt --duration 5 --resolution 720P \
  --out clips/s2-door-v4.mp4 2>&1 | tee logs/render-s2-door-v4.log
