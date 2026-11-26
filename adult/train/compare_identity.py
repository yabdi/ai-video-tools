#!/usr/bin/env python3
"""Build a side-by-side identity sheet: generated samples vs the film plate.

    .venv/bin/python adult/train/compare_identity.py sal
    .venv/bin/python adult/train/compare_identity.py mina

Reads adult/samples/<who>/<tag>/frame00.png (written by eval.sh) and the canonical
plate in adult/refs/<who>_ref.jpg, and writes adult/samples/<who>_compare.jpg.
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAGS = ["frontal", "threeq", "closeup", "smiling"]
TH = 320


def face_tile(path: str, size: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    # centre-crop to a square around the middle, then resize
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
    return im.resize((size, size), Image.LANCZOS)


def main() -> None:
    who = sys.argv[1] if len(sys.argv) > 1 else ""
    if who not in ("sal", "mina"):
        sys.exit("usage: compare_identity.py sal|mina")

    sdir = os.path.join(ROOT, "samples", who)
    ref = os.path.join(ROOT, "refs", f"{who}_ref.jpg")
    tiles: list[tuple[str, Image.Image]] = []
    if os.path.exists(ref):
        tiles.append(("film plate", face_tile(ref, TH)))
    for tag in TAGS:
        p = os.path.join(sdir, tag, "frame16.png")
        if os.path.exists(p):
            tiles.append((tag, face_tile(p, TH)))

    if len(tiles) < 2:
        sys.exit(f"not enough tiles for {who}: found {[t[0] for t in tiles]}")

    pad, label = 6, 22
    cols = len(tiles)
    sheet = Image.new("RGB", (cols * (TH + pad) + pad, TH + pad * 2 + label), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(tiles):
        x = pad + i * (TH + pad)
        sheet.paste(im, (x, pad))
        draw.text((x + 4, TH + pad + 4), name, fill=(220, 220, 220))
    out = os.path.join(sdir, f"{who}_compare.jpg")
    os.makedirs(sdir, exist_ok=True)
    sheet.save(out, quality=90)
    print(f"wrote {out} ({len(tiles)} tiles: {', '.join(t[0] for t in tiles)})")


if __name__ == "__main__":
    main()
