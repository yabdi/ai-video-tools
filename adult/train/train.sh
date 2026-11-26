#!/usr/bin/env bash
# Train a character LoRA for Sal or Mina on Wan 2.2 T2V-A14B (musubi-tuner).
#
# RunPod 4090 pods cap container RAM at 50 GB, and two 14B fp16 DiTs need ~64 GB
# to load, so each DiT is trained as its own LoRA:
#
#   ./train.sh sal low      # detail / identity half  (t2v low-noise, t<=875)
#   ./train.sh sal high     # structure half          (t2v high-noise, t>=875)
#   ./train.sh sal both     # only on a >=96 GB RAM host
#
# Load both halves at inference (two --lora_weight flags) for the full effect.
set -euo pipefail

WHO="${1:?usage: train.sh sal|mina [low|high|both]}"
MODE="${2:-low}"
shift 2 2>/dev/null || true
DO_CACHE=1
for a in "$@"; do [ "$a" = "--no-cache" ] && DO_CACHE=0; done

MUSUBI="${MUSUBI:-/workspace/musubi-tuner}"
MODELS="${MODELS:-/workspace/models}"
DATA_CFG="${DATA_CFG:-/workspace/configs/dataset_${WHO}.toml}"
OUT="${OUT:-/workspace/out}"
BLOCKS_TO_SWAP="${BLOCKS_TO_SWAP:-20}"   # 24 GB card
EPOCHS="${EPOCHS:-2}"
DIM="${DIM:-32}"
ALPHA="${ALPHA:-16}"
LR="${LR:-2e-4}"

DIT_LOW="$MODELS/wan2.2_t2v_low_noise_14B_fp16.safetensors"
DIT_HIGH="$MODELS/wan2.2_t2v_high_noise_14B_fp16.safetensors"
T5="$MODELS/models_t5_umt5-xxl-enc-bf16.pth"
VAE="$MODELS/wan_2.1_vae.safetensors"

for f in "$DIT_LOW" "$DIT_HIGH" "$T5" "$VAE" "$DATA_CFG"; do
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done
cd "$MUSUBI"
mkdir -p "$OUT"
SWAP=(); [ -n "$BLOCKS_TO_SWAP" ] && SWAP=(--blocks_to_swap "$BLOCKS_TO_SWAP")

if [ "$DO_CACHE" = 1 ]; then
  echo "== latent cache =="
  python src/musubi_tuner/wan_cache_latents.py \
    --dataset_config "$DATA_CFG" --vae "$VAE" --vae_cache_cpu
  echo "== text encoder cache =="
  python src/musubi_tuner/wan_cache_text_encoder_outputs.py \
    --dataset_config "$DATA_CFG" --t5 "$T5" --batch_size 8
fi

run() {  # $1 = low|high
  local dit name extra=()
  if [ "$1" = low ]; then
    dit="$DIT_LOW";  name="${WHO}_lora_low";  extra=(--max_timestep 875)
  else
    dit="$DIT_HIGH"; name="${WHO}_lora_high"; extra=(--min_timestep 875)
  fi
  echo "== training $name =="
  accelerate launch --num_cpu_threads_per_process 1 --mixed_precision fp16 \
    src/musubi_tuner/wan_train_network.py \
    --task t2v-A14B --dit "$dit" \
    --dataset_config "$DATA_CFG" \
    --sdpa --mixed_precision fp16 --fp8_base \
    --optimizer_type adamw8bit --learning_rate "$LR" --gradient_checkpointing \
    --max_data_loader_n_workers 2 --persistent_data_loader_workers \
    --network_module networks.lora_wan --network_dim "$DIM" --network_alpha "$ALPHA" \
    --timestep_sampling shift --discrete_flow_shift 5.0 \
    --preserve_distribution_shape "${extra[@]}" \
    --max_train_epochs "$EPOCHS" --save_every_n_epochs 1 --seed 42 \
    "${SWAP[@]}" \
    --output_dir "$OUT" --output_name "$name"
  echo "done: $OUT/$name.safetensors"
}

case "$MODE" in
  low)  run low ;;
  high) run high ;;
  both) run low; run high ;;
  *) echo "mode must be low|high|both" >&2; exit 1 ;;
esac
