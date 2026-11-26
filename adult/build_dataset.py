#!/usr/bin/env python3
"""Build per-character LoRA datasets from the film's clips.

Samples frames, detects faces with InsightFace, assigns each face to Sal or Mina by
cosine similarity against that character's reference image, crops with margin,
rejects soft/tiny/near-duplicate crops, and writes one .jpg + .txt caption per kept
frame.

    .venv/bin/python adult/tools/build_dataset.py --limit 2      # smoke test
    .venv/bin/python adult/tools/build_dataset.py                # full run

Writes adult/dataset/{sal,mina}/ plus adult/dataset/manifest.json.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from insightface.app import FaceAnalysis

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# character -> (reference image, trigger, base caption)
PEOPLE = {
    "sal": {
        "ref": "adult/refs/sal_ref.jpg",
        "trigger": "salchar",
        "base": "a Black man in his late forties, short cropped hair, strong jaw",
    },
    "mina": {
        "ref": "adult/refs/mina_ref.jpg",
        "trigger": "minachar",
        "base": "an East Asian woman in her late twenties, long dark hair, round tortoiseshell glasses",
    },
}

# scene folder -> wardrobe phrase per character
WARDROBE = {
    "scene 2": {"sal": "black knit cap, black leather coat, thick chain",
                "mina": "cream lace-collar cardigan, beige bow headband"},
    "scene 3": {"sal": "black leather coat over a black shirt",
                "mina": "cream lace-collar cardigan, beige bow headband"},
    "scene 4": {"sal": "plain black dress shirt, no cap",
                "mina": "oatmeal crew-neck sweater, open charcoal coat"},
    "scene 5": {"sal": "plain black dress shirt, no cap",
                "mina": "oatmeal crew-neck sweater, open charcoal coat"},
}


def ref_embedding(app: FaceAnalysis, path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        sys.exit(f"cannot read reference: {path}")
    faces = app.get(img)
    if not faces:
        sys.exit(f"no face in reference: {path}")
    f = max(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]))
    return f.normed_embedding


def ahash(bgr: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (8, 8), interpolation=cv2.INTER_AREA)
    return (g > g.mean()).flatten()


def crop_face(bgr: np.ndarray, bbox, margin: float, size: int) -> np.ndarray | None:
    x1, y1, x2, y2 = [float(v) for v in bbox]
    w, h = x2 - x1, y2 - y1
    side = max(w, h) * margin
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    X1, Y1 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
    X2, Y2 = int(min(bgr.shape[1], cx + side / 2)), int(min(bgr.shape[0], cy + side / 2))
    if X2 - X1 < 32 or Y2 - Y1 < 32:
        return None
    crop = bgr[Y1:Y2, X1:X2]
    return cv2.resize(crop, (size, size), interpolation=cv2.INTER_LANCZOS4)


def frames(clip: str, fps: float) -> list[np.ndarray]:
    """Decode a clip to BGR frames at `fps` using ffmpeg."""
    cmd = ["ffmpeg", "-v", "error", "-i", clip,
           "-vf", f"fps={fps}", "-f", "image2pipe", "-pix_fmt", "bgr24",
           "-vcodec", "rawvideo", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        print(f"  ffmpeg failed: {clip}: {p.stderr.decode()[:200]}", file=sys.stderr)
        return []
    # assume 1280x720 like every film clip; probe to be sure
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "csv=p=0", clip],
        capture_output=True, text=True)
    try:
        w, h = [int(v) for v in probe.stdout.strip().split(",")[:2]]
    except Exception:
        return []
    buf = np.frombuffer(p.stdout, dtype=np.uint8)
    if buf.size % (w * h * 3) != 0:
        return []
    return list(buf.reshape(-1, h, w, 3))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fps", type=float, default=2.0, help="sample rate per clip")
    ap.add_argument("--limit", type=int, default=0, help="only first N clips (smoke test)")
    ap.add_argument("--min-face", type=float, default=60.0, help="min face box side, px")
    ap.add_argument("--thresh", type=float, default=0.42, help="cosine sim to accept a match")
    ap.add_argument("--margin", type=float, default=1.9, help="crop margin around face box")
    ap.add_argument("--size", type=int, default=768, help="output square size")
    ap.add_argument("--sharp", type=float, default=25.0, help="min Laplacian variance")
    ap.add_argument("--dedup", type=int, default=6, help="max hamming distance for dupes")
    ap.add_argument("--scenes", default="scene 2,scene 3,scene 4,scene 5", help="comma list")
    ap.add_argument("--out", default="adult/dataset", help="output root")
    args = ap.parse_args()

    os.chdir(ROOT)
    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(640, 640))

    refs = {k: ref_embedding(app, v["ref"]) for k, v in PEOPLE.items()}

    clips = []
    for scene in [x.strip() for x in args.scenes.split(",") if x.strip()]:
        d = os.path.join(ROOT, scene, "clips")
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".mp4"):
                continue
            if f.endswith(("-cn.mp4", "-ko.mp4")):
                continue
            clips.append((scene, os.path.join(d, f)))
    if args.limit:
        clips = clips[: args.limit]
    print(f"{len(clips)} clips")

    kept: dict[str, list[np.ndarray]] = {k: [] for k in PEOPLE}
    manifest = []
    for scene, clip in clips:
        name = os.path.basename(clip)[:-4]
        fr = frames(clip, args.fps)
        print(f"{scene}/{name}: {len(fr)} frames")
        for i, bgr in enumerate(fr):
            faces = app.get(bgr)
            if not faces:
                continue
            for face in faces:
                x1, y1, x2, y2 = face.bbox
                if min(x2 - x1, y2 - y1) < args.min_face:
                    continue
                emb = face.normed_embedding
                scores = {k: float(np.dot(emb, refs[k])) for k in refs}
                who = max(scores, key=scores.get)
                if scores[who] < args.thresh:
                    continue
                # sharpness on the NATIVE crop: upscaling to `size` smooths the
                # gradient and made every real frame look like a reject
                fx1, fy1, fx2, fy2 = [int(v) for v in face.bbox]
                native = bgr[max(0, fy1):fy2, max(0, fx1):fx2]
                if native.size == 0:
                    continue
                if cv2.Laplacian(cv2.cvtColor(native, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var() < args.sharp:
                    continue
                crop = crop_face(bgr, face.bbox, args.margin, args.size)
                if crop is None:
                    continue
                h = ahash(crop)
                if any(int(np.count_nonzero(h != k)) <= args.dedup for k in kept[who]):
                    continue
                kept[who].append(h)
                outdir = os.path.join(ROOT, args.out, who)
                os.makedirs(outdir, exist_ok=True)
                stem = f"{who}_{scene.replace(' ', '')}_{name}_{i:02d}"
                cv2.imwrite(os.path.join(outdir, stem + ".jpg"), crop,
                            [cv2.IMWRITE_JPEG_QUALITY, 95])
                caption = (f"{PEOPLE[who]['trigger']}, {PEOPLE[who]['base']}, "
                           f"{WARDROBE[scene][who]}, film still, neutral lighting")
                with open(os.path.join(outdir, stem + ".txt"), "w") as fh:
                    fh.write(caption + "\n")
                manifest.append({"file": f"{who}/{stem}.jpg", "person": who, "scene": scene,
                                 "clip": name, "frame": i, "sim": round(scores[who], 3)})
                break  # one face per frame per person is enough
    os.makedirs(os.path.join(ROOT, args.out), exist_ok=True)
    with open(os.path.join(ROOT, args.out, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    for k in PEOPLE:
        print(f"{k}: {sum(1 for m in manifest if m['person'] == k)} images")


if __name__ == "__main__":
    main()
