#!/usr/bin/env python3
"""Generate a short video that keeps YOUR face, using Gemini Omni 1.2 Flash.

Usage:
    python make_video_face.py me.jpg
    python make_video_face.py me1.jpg,me2.jpg,me3.jpg --prompt "..." --duration 5s
    python make_video_face.py me.jpg --task image_to_video      # animate the photo itself

The photo(s) are sent as reference images; the model re-renders the same person
in a new scene. Use 1-5 photos, ideally front-facing, well lit, different angles.
"""

import argparse
import base64
import mimetypes
import os
import sys

from google import genai

MODEL = "gemini-omni-1.2-flash"

DEFAULT_PROMPT = (
    "The person in the reference photo stands on a rooftop at golden hour, "
    "looks toward the camera and smiles, hair moving in the wind. "
    "Cinematic 35mm film look, shallow depth of field, natural ambient sound."
)


def load_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        token_path = os.path.expanduser("~/.config/gemini/token")
        if os.path.exists(token_path):
            with open(token_path) as f:
                key = f.read().strip()
    if not key:
        sys.exit("Error: set GEMINI_API_KEY or create ~/.config/gemini/token")
    return key


def image_part(path: str) -> dict:
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return {"type": "image", "data": data, "mime_type": mime}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("photos", help="one photo, or several separated by commas")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--duration", default="5s", help="3s-15s, e.g. 5s")
    ap.add_argument("--resolution", default="720p",
                    choices=["360p", "720p", "1080p", "4k"])
    ap.add_argument("--aspect-ratio", default="16:9", choices=["16:9", "9:16"])
    ap.add_argument("--task", default="reference_to_video",
                    choices=["reference_to_video", "image_to_video"],
                    help="reference_to_video keeps the face in a NEW scene; "
                         "image_to_video animates the photo you pass")
    ap.add_argument("--out", default="face_clip.mp4")
    args = ap.parse_args()

    photos = [p.strip() for p in args.photos.split(",") if p.strip()]
    for p in photos:
        if not os.path.exists(p):
            sys.exit(f"Error: photo not found: {p}")
    if len(photos) > 5:
        sys.exit("Error: at most 5 reference photos")

    # Omni video models are only served on v1beta; the SDK default (v1) 404s.
    client = genai.Client(api_key=load_api_key(),
                          http_options={"api_version": "v1beta"})
    parts = [image_part(p) for p in photos] + [{"type": "text", "text": args.prompt}]

    result = client.interactions.create(
        model=MODEL,
        input=parts,
        generation_config={"video_config": {"task": args.task}},
        response_format={
            "type": "video",
            "duration": args.duration,
            "resolution": args.resolution,
            "aspect_ratio": args.aspect_ratio,
        },
    )

    with open(args.out, "wb") as f:
        f.write(base64.b64decode(result.output_video.data))

    print(f"interaction: {result.id}")
    print(f"wrote: {args.out}  ({args.duration}, {args.resolution}, {args.aspect_ratio})")


if __name__ == "__main__":
    main()
