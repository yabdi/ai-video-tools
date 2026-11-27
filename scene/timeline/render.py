#!/usr/bin/env python3
"""Render one beat of scene 6/7 on Venice (MiniMax H3 Chili R2V).

    aiv-render --shot s03-hello
    aiv-render --shot s03-hello --loc park_mall --out clips/s03-hello.mp4
    aiv-render --shot s13-wd40 --loc flat_radiator --refs sal,flat_radiator

Queue -> poll -> download. Key: ~/.config/venice/.env (VENICE_API_KEY), never printed.
References, in order: samples/sal_flat.jpg (Image1), samples/mina_flat.jpg (Image2),
samples/<loc>.jpg (Image3).

`--refs` overrides that set — a comma list of `sal`, `mina`, or any plate stem, and the
order becomes Image1..ImageN. Pass ONLY the people who are actually in frame: a character
left in the reference set gets rendered even when the prompt says they are off-screen or
have already left (an off-frame line grew a second pair of hands, and "she has
gone" put him front and centre). Renumber the prompt's `@ImageN` blocks to match.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
# the reference plates are per episode (build.conf ref_sal / ref_mina)
sys.path.insert(0, os.path.join(os.environ.get("AIV_REPO", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")), "lib"))
from aivconf import conf  # noqa: E402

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


class Transient(Exception):
    def __init__(self, code, body):
        self.code, self.body = code, body
        super().__init__(f"HTTP {code}: {body}")


def call_retry(path: str, payload: dict, raw: bool = False, tries: int = 8):
    delay = 5
    for i in range(tries):
        try:
            return call(path, payload, raw)
        except Transient as ex:
            if i == tries - 1:
                raise SystemExit(f"gave up after {tries} tries: {ex}")
            print(f"  [{ex.code} transient] retrying in {delay}s", flush=True)
            time.sleep(delay)
            delay = min(delay * 1.6, 60)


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
        # 429 (model overloaded / throttled) and 5xx are transient: back off and retry.
        # Everything else is fatal (policy rejection, bad param, spend limit): never retry.
        if e.code == 429 or e.code >= 500:
            raise Transient(e.code, body[:300])
        raise SystemExit(f"HTTP {e.code} on {path}: {body[:600]}")
    except urllib.error.URLError as e:
        # a dropped connection mid-poll is not a policy answer
        raise Transient(0, str(e.reason)[:300])


def b64(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()



def load_cast():
    """role -> (display name, reference image), from cast.tsv in this project folder.

    The cast is data, not code: a new character is a line in cast.tsv. Falls back to the
    folders this repo grew up on when there is no cast.tsv, so an older project still
    renders.
    """
    path = os.path.join(os.environ.get("AIV_DIR") or ".", "cast.tsv")
    if os.path.exists(path):
        table = {}
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = [x.strip() for x in line.split("\t")]
                if len(parts) >= 2:
                    role, display = parts[0], parts[1]
                    ref = parts[2] if len(parts) > 2 and parts[2] else f"samples/{role}_ref.jpg"
                    table[role] = (display, conf(f"ref_{role}", ref))
        if table:
            return table
    sys.exit("no cast.tsv in this project — add one (role<TAB>display<TAB>reference), or "
             "pass --refs explicitly")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", required=True)
    ap.add_argument("--model", default="minimax-h3-chili-reference-to-video")
    ap.add_argument("--duration", default="6s")
    ap.add_argument("--resolution", default="768P")
    ap.add_argument("--ratio", default="16:9")
    ap.add_argument("--loc", default="park_path", help="location plate stem in samples/")
    ap.add_argument("--out", default=None)
    ap.add_argument("--poll", type=int, default=8)
    ap.add_argument("--prompt-dir", default="prompts/en")
    ap.add_argument("--no-refs", action="store_true")
    ap.add_argument("--refs", default=None,
                    help="comma list overriding the default sal,mina,<loc> reference set "
                         "(e.g. sal,flat_radiator). Order becomes Image1..ImageN.")
    args = ap.parse_args()

    prompt = open(os.path.join(SCENE, args.prompt_dir, f"{args.shot}.txt")).read().strip()
    out = args.out or os.path.join(SCENE, "clips", f"{args.shot}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    payload = {
        "model": args.model, "prompt": prompt, "duration": args.duration,
        "resolution": args.resolution, "aspect_ratio": args.ratio,
    }
    if not args.no_refs:
        table = load_cast()
        if args.refs:
            refs = []
            for name in [x.strip() for x in args.refs.split(",") if x.strip()]:
                refs.append(table.get(name, (name, f"samples/{name}_ref.jpg")))
        else:
            refs = list(table.values()) + [("Plate", f"samples/{args.loc}_ref.jpg")]
        payload["image_references"] = [
            {"image_url": b64(os.path.join(SCENE, p)), "type": "subject", "ref_name": n}
            for n, p in refs]

    q = call_retry("/video/queue", payload)
    qid = q.get("queue_id") or q.get("id") or (q.get("data") or {}).get("queue_id")
    print(f"queued {args.shot}: id={qid} {args.duration} {args.resolution} loc={args.loc}", flush=True)
    if not qid:
        print(json.dumps(q)[:500]); sys.exit(1)

    url = q.get("download_url") or (q.get("data") or {}).get("download_url")
    t0 = time.time()
    while True:
        if url:
            with urllib.request.urlopen(url, timeout=300) as r:
                open(out, "wb").write(r.read())
            break
        r = call_retry("/video/retrieve", {"model": args.model, "queue_id": qid}, raw=True)
        if isinstance(r, bytes) and len(r) > 10000:
            open(out, "wb").write(r); break
        if isinstance(r, dict):
            url = r.get("download_url")
            st = r.get("status") or r.get("state")
            if st and st.upper() in ("COMPLETED", "SUCCEEDED") and not url:
                print(json.dumps(r)[:400])
        if time.time() - t0 > 1200:
            sys.exit(f"timeout waiting for {args.shot}")
        time.sleep(args.poll)
        print(f"  [{int(time.time()-t0)}s] waiting", flush=True)

    print(f"wrote {out} ({os.path.getsize(out)/1e6:.1f} MB, {int(time.time()-t0)}s)", flush=True)


if __name__ == "__main__":
    main()
