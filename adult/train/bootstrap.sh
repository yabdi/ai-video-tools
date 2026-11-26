#!/usr/bin/env bash
# One-shot pod bootstrap for the Sal/Mina LoRA training.
# Runs ON THE POD after the datasets are rsynced. Idempotent: re-running skips what exists.
#
#   bash /workspace/train/bootstrap.sh sal     # set up + train Sal
#   bash /workspace/train/bootstrap.sh mina
#   bash /workspace/train/bootstrap.sh both
#
# Logs to /workspace/logs/. Safe to run under tmux/nohup.
set -euo pipefail
export PIP_BREAK_SYSTEM_PACKAGES=1   # Ubuntu 24.04 system python (throwaway pod)

WHO="${1:-both}"
MUSUBI=/workspace/musubi-tuner
MODELS=/workspace/models
DL=/workspace/dl
mkdir -p "$MODELS" "$DL" /workspace/logs /workspace/out /workspace/configs
exec > >(tee -a "/workspace/logs/bootstrap-$(date +%H%M).log") 2>&1
echo "== bootstrap $(date -Is) for: $WHO =="

# ---- 1. musubi-tuner --------------------------------------------------------
if [ ! -d "$MUSUBI" ]; then
  git clone https://github.com/kohya-ss/musubi-tuner "$MUSUBI"
fi
cd "$MUSUBI"
python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())" \
  || pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install -q -e .
pip install -q ascii-magic matplotlib tensorboard

# ---- 2. models --------------------------------------------------------------
# huggingface-cli is deprecated in 2026 images: use `hf download` with explicit files
if [ ! -f "$MODELS/wan2.2_t2v_high_noise_14B_fp16.safetensors" ]; then
  hf download Comfy-Org/Wan_2.2_ComfyUI_Repackaged \
    split_files/diffusion_models/wan2.2_t2v_high_noise_14B_fp16.safetensors \
    split_files/diffusion_models/wan2.2_t2v_low_noise_14B_fp16.safetensors \
    split_files/vae/wan_2.1_vae.safetensors \
    --local-dir "$DL"
  # move (not copy): 66 GB of DiT + 10 GB T5 will not fit on a 100 GB disk twice
  mv -f "$DL/split_files/diffusion_models/wan2.2_t2v_high_noise_14B_fp16.safetensors" "$MODELS/"
  mv -f "$DL/split_files/diffusion_models/wan2.2_t2v_low_noise_14B_fp16.safetensors"  "$MODELS/"
  mv -f "$DL/split_files/vae/wan_2.1_vae.safetensors" "$MODELS/"
fi
if [ ! -f "$MODELS/models_t5_umt5-xxl-enc-bf16.pth" ]; then
  hf download Wan-AI/Wan2.1-I2V-14B-720P models_t5_umt5-xxl-enc-bf16.pth --local-dir "$DL"
  mv -f "$DL/models_t5_umt5-xxl-enc-bf16.pth" "$MODELS/"
fi
rm -rf "$DL"

# ---- 3. verify everything train.sh depends on ------------------------------
missing=0
for f in wan2.2_t2v_high_noise_14B_fp16.safetensors \
         wan2.2_t2v_low_noise_14B_fp16.safetensors \
         models_t5_umt5-xxl-enc-bf16.pth wan_2.1_vae.safetensors; do
  if [ -f "$MODELS/$f" ]; then
    printf '  OK  %-46s %s\n' "$f" "$(du -h "$MODELS/$f" | cut -f1)"
  else
    printf '  MISSING %s\n' "$f"; missing=1
  fi
done
[ -d /workspace/data/sal ]  || { echo "MISSING /workspace/data/sal";  missing=1; }
[ -d /workspace/data/mina ] || { echo "MISSING /workspace/data/mina"; missing=1; }
[ "$missing" = 0 ] || { echo "FATAL: fix the above before training"; exit 1; }

# ---- 4. train ---------------------------------------------------------------
cp /workspace/train/dataset_*.toml /workspace/configs/ 2>/dev/null || true
chmod +x /workspace/train/train.sh
export MUSUBI MODELS OUT=/workspace/out

case "$WHO" in
  sal)  bash /workspace/train/train.sh sal ;;
  mina) bash /workspace/train/train.sh mina ;;
  both) bash /workspace/train/train.sh sal && bash /workspace/train/train.sh mina ;;
  *) echo "usage: bootstrap.sh sal|mina|both" >&2; exit 1 ;;
esac

echo "== finished $(date -Is) =="
ls -lh /workspace/out/
