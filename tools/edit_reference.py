#!/usr/bin/env python3
"""Edit a reference photo with Gemini image models (REST, no SDK needed).

Usage:
    python edit_reference.py --image in.jpg --prompt "..." --out out.jpg \
        [--model gemini-3-pro-image] [--aspect 16:9]
    python edit_reference.py --prompt "..." --out new.jpg --aspect 16:9   # text-to-image

The key is ~/.config/gemini/token (or GEMINI_API_KEY). Writes the first image part
returned to --out and prints the model's text, if any.
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta/models/"


def key() -> str:
    k = os.environ.get("GEMINI_API_KEY")
    if not k:
        p = os.path.expanduser("~/.config/gemini/token")
        if os.path.exists(p):
            k = open(p).read().strip()
    if not k:
        sys.exit("no Gemini API key (env GEMINI_API_KEY or ~/.config/gemini/token)")
    return k


def edit(image_paths: list[str], prompt: str, model: str, aspect: str | None) -> tuple[bytes | None, str]:
    parts = [{"text": prompt}]
    for ip in image_paths:
        mime = mimetypes.guess_type(ip)[0] or "image/jpeg"
        b64 = base64.b64encode(open(ip, "rb").read()).decode()
        parts.append({"inline_data": {"mime_type": mime, "data": b64}})
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"]},
    }
    if aspect:
        body["generationConfig"]["imageConfig"] = {"aspectRatio": aspect}

    req = urllib.request.Request(
        BASE + model + ":generateContent",
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key(), "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:600]}")

    img, text = None, []
    for cand in resp.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                img = base64.b64decode(part["inlineData"]["data"])
            elif "inline_data" in part:
                img = base64.b64decode(part["inline_data"]["data"])
            elif "text" in part:
                text.append(part["text"])
    return img, " ".join(text).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", action="append", default=None,
                    help="reference image; repeat for Image 2..n (order matters). "
                         "Omit to generate from the prompt alone (text-to-image).")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="gemini-3-pro-image")
    ap.add_argument("--aspect", default=None, help="e.g. 16:9, 1:1 (optional)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    for ip in a.image or []:
        if not os.path.exists(ip):
            sys.exit(f"image not found: {ip}")
    img, text = edit(a.image or [], a.prompt, a.model, a.aspect)
    if text:
        print("model text:", text[:500])
    if not img:
        sys.exit("no image part in response")
    open(a.out, "wb").write(img)
    print(f"wrote {a.out} ({len(img)} bytes)")


if __name__ == "__main__":
    main()
