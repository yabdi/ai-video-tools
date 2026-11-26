#!/usr/bin/env bash
# Setup for SAMPLING only (no training): musubi + the low-noise DiT + VAE + T5.
# The high-noise DiT is skipped — eval.sh infers with --dit <low> only, so it is
# 32.8 GB we do not need.
set -euo pipefail
export PIP_BREAK_SYSTEM_PACKAGES=1

MUSUBI=/workspace/musubi-tuner
MODELS=/workspace/models
DL=/workspace/dl
mkdir -p "$MODELS" "$DL" /workspace/logs /workspace/out /workspace/samples

if [ ! -d "$MUSUBI" ]; then
  git clone https://github.com/kohya-ss/musubi-tuner "$MUSUBI"
fi
cd "$MUSUBI"
pip install -q -e .
pip install -q ascii-magic matplotlib tensorboard

if [ ! -f "$MODELS/wan2.2_t2v_low_noise_14B_fp16.safetensors" ]; then
  hf download Comfy-Org/Wan_2.2_ComfyUI_Repackaged \
    split_files/diffusion_models/wan2.2_t2v_low_noise_14B_fp16.safetensors \
    split_files/vae/wan_2.1_vae.safetensors \
    --local-dir "$DL"
  mv -f "$DL/split_files/diffusion_models/wan2.2_t2v_low_noise_14B_fp16.safetensors" "$MODELS/"
  mv -f "$DL/split_files/vae/wan_2.1_vae.safetensors" "$MODELS/"
fi
if [ ! -f "$MODELS/models_t5_umt5-xxl-enc-bf16.pth" ]; then
  hf download Wan-AI/Wan2.1-I2V-14B-720P models_t5_umt5-xxl-enc-bf16.pth --local-dir "$DL"
  mv -f "$DL/models_t5_umt5-xxl-enc-bf16.pth" "$MODELS/"
fi
rm -rf "$DL"

for f in wan2.2_t2v_low_noise_14B_fp16.safetensors wan_2.1_vae.safetensors models_t5_umt5-xxl-enc-bf16.pth; do
  [ -f "$MODELS/$f" ] && printf 'OK   %-46s %s\n' "$f" "$(du -h "$MODELS/$f" | cut -f1)" \
                      || printf 'MISS %s\n' "$f"
done
echo "setup done"
