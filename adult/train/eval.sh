#!/usr/bin/env bash
# Sample a trained character LoRA and pull identity frames for review.
#
#   ./eval.sh sal          # uses sal_lora_low.safetensors
#   ./eval.sh mina
#
# Writes /workspace/samples/<who>/*.mp4 and frame 0/16 PNGs.
set -euo pipefail

WHO="${1:?usage: eval.sh sal|mina}"
MUSUBI="${MUSUBI:-/workspace/musubi-tuner}"
MODELS="${MODELS:-/workspace/models}"
OUT="${OUT:-/workspace/out}"
SAMP="${SAMP:-/workspace/samples}"
LORA="${LORA:-$OUT/${WHO}_lora_low.safetensors}"

[ -f "$LORA" ] || { echo "missing LoRA: $LORA" >&2; exit 1; }
mkdir -p "$SAMP/$WHO"
cd "$MUSUBI"

if [ "$WHO" = sal ]; then
  BASE="a Black man in his late forties, short cropped hair, strong jaw, plain black dress shirt, no cap"
else
  BASE="an East Asian woman in her late twenties, long dark hair, round tortoiseshell glasses, oatmeal crew-neck sweater, open charcoal coat"
fi

run() {  # $1 = tag, $2 = prompt
  local out="$SAMP/$WHO/$1"
  if ls "$out"/*.mp4 >/dev/null 2>&1; then echo "== $1 (already rendered, skip) =="; return 0; fi
  echo "== $1 =="
  python src/musubi_tuner/wan_generate_video.py --fp8 --task t2v-A14B \
    --dit "$MODELS/wan2.2_t2v_low_noise_14B_fp16.safetensors" \
    --vae "$MODELS/wan_2.1_vae.safetensors" --t5 "$MODELS/models_t5_umt5-xxl-enc-bf16.pth" \
    --lora_weight "$LORA" --lora_multiplier 1.0 --fp8_t5 --lazy_loading \
    --video_size 480 832 --video_length 17 --infer_steps 20 --seed 42 \
    --prompt "$2" --save_path "$out" 2>&1 | tail -3
  # first and middle frame for the identity sheet
  local mp4
  mp4=$(find "$out" -name '*.mp4' | head -1)
  if [ -n "$mp4" ]; then
    ffmpeg -v error -y -i "$mp4" -frames:v 1 "$out/frame00.png"
    ffmpeg -v error -y -ss 0.5 -i "$mp4" -frames:v 1 "$out/frame16.png"
    echo "frames: $out/frame00.png"
  fi
}

run frontal  "${WHO}char, $BASE, standing in a plain room, facing the camera, neutral expression, soft even light"
run threeq   "${WHO}char, $BASE, three-quarter view, looking slightly off camera, neutral expression, soft light"
run closeup  "close-up portrait of ${WHO}char, $BASE, looking at the lens, neutral expression, plain warm-grey background"
run smiling  "${WHO}char, $BASE, a warm open smile, facing the camera, plain room"

echo "done: $SAMP/$WHO"
