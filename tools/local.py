#!/usr/bin/env python3
"""Local text-to-video generator (LTX-Video 0.9.5) for my-ai-video.

Companion to make_video_qwen.py: re-renders a beat *on this laptop* (GTX 1660 Ti,
6 GB) instead of the cloud. The cloud Wan 3.0 / QwenCloud path remains the tool
for the film's final 720p look; this is the local fallback for quick drafts and
re-shoots when the cloud is unavailable.

Setup (done by the installer):
  * venv:   ~/.venvs/video  (torch cu126 + diffusers + transformers + bitsandbytes)
  * models: ~/models/ltx-video-0.9.5/  (transformer + vae + tokenizer + scheduler,
            with text_encoder -> ../ltx-t5-xxl symlink = city96/t5-v1_1-xxl-encoder-bf16)

Hardware reality (read this before judging a run):
  * GTX 1660 Ti = Turing SM75: no native bf16/fp8 tensor cores -> fp16.
  * 6 GB VRAM -> block/leaf group offloading + VAE tiling (wired below).
  * The full weight set is ~16 GB (T5-XXL is 9.5 GB and is the ONLY text encoder
    with the 4096-dim output LTX's transformer expects). On this 14 GB RAM laptop
    that means the load swaps heavily and may be OOM-killed if other apps are
    running. Close the browser / other heavy apps before a run, or run on a
    machine with >= 32 GB RAM. A `--t5-8bit` option (bitsandbytes) halves the
    T5 but needs the T5 re-sharded first (see notes at bottom).

Usage:
  ~/.venvs/video/bin/python make_video_local.py \
      --prompt "a woman walks down a dim alley at night" --out beat.mp4
  ~/.venvs/video/bin/python make_video_local.py \
      --prompt-file prompts/en/shot01.txt --duration 5 --out beat.mp4
  ~/.venvs/video/bin/python make_video_local.py --check   # print config, no load
"""

import argparse
import os
import sys
import time

import torch
from diffusers import LTXPipeline
from diffusers.hooks import apply_group_offloading
from diffusers.utils import export_to_video

MODELS_DIR = os.path.expanduser("~/models")
LTX_DIR = os.path.join(MODELS_DIR, "ltx-video-0.9.5")   # Lightricks/LTX-Video-0.9.5 (+ text_encoder symlink)

DEFAULT_NEGATIVE = "worst quality, inconsistent motion, blurry, jittery, distorted"


def snap_frames(seconds: int, fps: int) -> int:
    """LTX wants num_frames = 8n + 1."""
    raw = seconds * fps
    return max(9, ((raw - 1) // 8) * 8 + 1)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Local LTX-Video text-to-video generator (6 GB GPU, 14 GB RAM)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt", help="text prompt")
    src.add_argument("--prompt-file", help="read prompt from a file")
    src.add_argument("--check", action="store_true", help="print config and exit (no model load)")
    ap.add_argument("--negative-prompt", default=DEFAULT_NEGATIVE)
    ap.add_argument("--out", default="out_local.mp4", help="output .mp4 path")
    ap.add_argument("--width", type=int, default=512)
    ap.add_argument("--height", type=int, default=512)
    ap.add_argument("--duration", type=int, default=None, help="seconds (overrides --num-frames)")
    ap.add_argument("--num-frames", type=int, default=121, help="frames (must be 8n+1)")
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--steps", type=int, default=30, help="denoising steps (quality vs speed)")
    ap.add_argument("--guidance-scale", type=float, default=5.0, help="5.0 for 0.9.5 (distilled=1.0)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--models-dir", default=MODELS_DIR)
    return ap


def main() -> int:
    args = build_parser().parse_args()

    ltx_dir = os.path.join(args.models_dir, "ltx-video-0.9.5")
    num_frames = snap_frames(args.duration, args.fps) if args.duration else args.num_frames

    if args.check:
        cuda = torch.cuda.is_available()
        print(f"device            : {'cuda' if cuda else 'cpu'}"
              + (f" ({torch.cuda.get_device_name(0)})" if cuda else ""))
        print("dtype             : torch.float16 (group offload + VAE tiling)")
        print(f"ltx pipeline      : {ltx_dir}")
        print(f"resolution        : {args.width}x{args.height}  frames={num_frames}  fps={args.fps}")
        print(f"steps             : {args.steps}  guidance={args.guidance_scale}  seed={args.seed}")
        print(f"output            : {args.out}")
        return 0

    prompt = args.prompt
    if args.prompt_file:
        prompt = open(args.prompt_file).read().strip()
    if not prompt:
        print("error: empty prompt", file=sys.stderr)
        return 2

    if not os.path.isdir(ltx_dir):
        print(f"error: missing model dir {ltx_dir} — run the model download first", file=sys.stderr)
        return 2

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[local-ltx] device={device}" + (f" ({torch.cuda.get_device_name(0)}, "
          f"{torch.cuda.get_device_properties(0).total_memory/1e9:.1f} GB VRAM)" if device == "cuda" else ""),
          flush=True)
    if device != "cuda":
        print("[local-ltx] warning: no CUDA device, CPU fallback will be extremely slow", flush=True)

    print("[local-ltx] loading LTX pipeline (fp16) ...", flush=True)
    t0 = time.time()
    pipe = LTXPipeline.from_pretrained(ltx_dir, torch_dtype=torch.float16)
    print(f"[local-ltx] loaded ({time.time()-t0:.0f}s)", flush=True)

    if device == "cuda":
        onload = torch.device("cuda")
        offload = torch.device("cpu")
        pipe.transformer.enable_group_offload(
            onload_device=onload, offload_device=offload, offload_type="leaf_level", use_stream=True
        )
        apply_group_offloading(
            pipe.text_encoder, onload_device=onload, offload_device=offload,
            offload_type="block_level", num_blocks_per_group=2,
        )
    pipe.vae.enable_tiling()

    generator = torch.Generator(device="cpu").manual_seed(args.seed) if args.seed is not None else None

    print(f"[local-ltx] generating {num_frames} frames @ {args.width}x{args.height}, "
          f"{args.steps} steps, guidance {args.guidance_scale} ...", flush=True)
    g = time.time()
    frames = pipe(
        prompt=prompt,
        negative_prompt=args.negative_prompt,
        width=args.width,
        height=args.height,
        num_frames=num_frames,
        frame_rate=args.fps,
        num_inference_steps=args.steps,
        guidance_scale=args.guidance_scale,
        decode_timestep=0.05,
        decode_noise_scale=0.025,
        generator=generator,
    ).frames[0]
    dt = time.time() - g
    print(f"[local-ltx] generated {len(frames)} frames in {dt:.1f}s ({dt/len(frames)*1000:.0f} ms/frame)", flush=True)

    export_to_video(frames, args.out, fps=args.fps)
    print(f"[local-ltx] wrote {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
