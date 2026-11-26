#!/usr/bin/env python3
"""Render one shot of scene-01 on Venice (Wan 2.7, uncensored).

    aiv-render --shot s1
    aiv-render --shot s3 --duration 10s --out clips/s3-take2.mp4

Queue -> poll -> download. Key: ~/.config/venice/.env (VENICE_API_KEY), never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://api.venice.ai/api/v1"
SCENE = os.path.dirname(os.path.abspath(__file__))


def key() -> str:
    p = os.path.expanduser("~/.config/venice/.env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line.startswith("VENICE_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    k = os.environ.get("VENICE_API_KEY")
    if not k:
        sys.exit("no VENICE_API_KEY (env or ~/.config/venice/.env)")
    return k


def call(path: str, payload: dict, raw: bool = False):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            blob = r.read()
            ctype = r.headers.get("Content-Type", "")
            return blob if (raw or ctype.startswith("video")) else json.loads(blob)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        # 4xx other than 429 is fatal (policy rejection, bad param): never retry
        raise SystemExit(f"HTTP {e.code} on {path}: {body[:600]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", required=True)
    ap.add_argument("--model", default="wan-2-7-text-to-video")
    ap.add_argument("--duration", default="5s", choices=["5s", "10s", "15s"])
    ap.add_argument("--resolution", default="720p", choices=["720p", "1080p", "768P", "1080P"])
    ap.add_argument("--ratio", default="16:9")
    ap.add_argument("--out", default=None)
    ap.add_argument("--poll", type=int, default=10)
    ap.add_argument("--prompt-dir", default="prompts")
    ap.add_argument("--ref", action="append", default=[],
                    help="reference image path or URL; ref_name = filename stem (repeatable)")
    args = ap.parse_args()

    prompt = open(os.path.join(SCENE, args.prompt_dir, f"{args.shot}.txt")).read().strip()
    out = args.out or os.path.join(SCENE, "clips", f"{args.shot}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    payload = {
        "model": args.model, "prompt": prompt, "duration": args.duration,
        "resolution": args.resolution, "aspect_ratio": args.ratio,
    }
    if args.model.startswith("wan-2-7-reference"):
        payload.pop("aspect_ratio", None)   # R2V derives the ratio from the references
    if args.ref:
        refs = []
        for r in args.ref:
            if r.startswith("http"):
                url = r
            else:
                import base64, mimetypes
                mime = mimetypes.guess_type(r)[0] or "image/jpeg"
                url = f"data:{mime};base64," + base64.b64encode(open(r, "rb").read()).decode()
            refs.append({"image_url": url, "type": "subject",
                         "ref_name": os.path.splitext(os.path.basename(r))[0].split("_")[0].capitalize()})
        payload["image_references"] = refs
    q = call("/video/queue", payload)
    qid = q.get("queue_id") or q.get("id") or (q.get("data") or {}).get("queue_id")
    print(f"queued {args.shot}: id={qid} duration={args.duration} res={args.resolution}")
    if not qid:
        print(json.dumps(q)[:500]); sys.exit(1)

    url = q.get("download_url") or (q.get("data") or {}).get("download_url")
    t0 = time.time()
    while True:
        if url:
            with urllib.request.urlopen(url, timeout=300) as r:
                open(out, "wb").write(r.read())
            break
        try:
            r = call("/video/retrieve", {"model": args.model, "queue_id": qid}, raw=True)
            if isinstance(r, bytes) and len(r) > 10000:
                open(out, "wb").write(r); break
            if isinstance(r, dict):
                url = r.get("download_url")
                st = r.get("status") or r.get("state")
                if st and st.upper() in ("COMPLETED", "SUCCEEDED") and not url:
                    print(json.dumps(r)[:400])
                elif url:
                    continue
        except SystemExit:
            raise   # fatal: policy rejection or bad request, not a transient wait
        if time.time() - t0 > 1800:
            sys.exit(f"timeout waiting for {args.shot}")
        time.sleep(args.poll)
        print(f"  [{int(time.time()-t0)}s] waiting", flush=True)

    print(f"wrote {out} ({os.path.getsize(out)/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
