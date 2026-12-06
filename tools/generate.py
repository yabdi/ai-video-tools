#!/usr/bin/env python3
"""Generate a video with QwenCloud (Wan 3.0 / Wan 2.6) as a comparison to Gemini Omni.

Usage:
    aiv-generate --image selfie.jpg --prompt "..." --duration 20 --out q.mp4
    aiv-generate --prompt "a kitten on a rooftop" --duration 5 --out t2v.mp4
    aiv-generate --image selfie.jpg --prompt-file p.txt --task r2v

The API is DashScope-style: POST an async task, poll GET /tasks/{id}, download the
mp4 from output.video_url. The key lives in ~/.config/qwencloud/token; it is never
printed.
"""

import argparse
import base64
import json
import mimetypes
import os
import socket
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://ap-southeast-1.maas.qwencloudapi.com/api/v1"
CREATE = BASE + "/services/aigc/video-generation/video-synthesis"
TASK = BASE + "/tasks/"


def token() -> str:
    tok = os.environ.get("DASHSCOPE_API_KEY") or os.environ.get("QWENCLOUD_TOKEN")
    if not tok:
        path = os.path.expanduser("~/.config/qwencloud/token")
        if os.path.exists(path):
            with open(path) as f:
                tok = f.read().strip()
    if not tok:
        sys.exit("Error: no QwenCloud token (env DASHSCOPE_API_KEY or ~/.config/qwencloud/token)")
    return tok


RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}

# --- reachable-address pinning ------------------------------------------------------
# The QwenCloud host publishes two A records, and one of them intermittently black-holes
# new TCP connections. urllib then sits in SYN-SENT for its full timeout, so a submit can
# take minutes and fail without ever reaching the API (measured 2026-12-05: one of three
# test renders never left the machine, twice). Probing both addresses and handing urllib
# only the one that answers makes a submit instant, and the probe result is cached so it
# costs one connect every minute at most.
_HOST = urllib.parse.urlparse(BASE).hostname
_PIN = {"at": 0.0, "addrs": []}
_ORIG_GAI = socket.getaddrinfo


def _probe(sockaddr, timeout=1.5):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(sockaddr)
        return True
    except OSError:
        return False
    finally:
        s.close()


def _reachable(host, port):
    now = time.time()
    if _PIN["addrs"] and now - _PIN["at"] < 60:
        return _PIN["addrs"]
    try:
        infos = _ORIG_GAI(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return []
    good = [i for i in infos if _probe(i[4])]
    if good:
        _PIN["at"] = now
        _PIN["addrs"] = good
    return good


def _pin_getaddrinfo(host, port, *args, **kwargs):
    if host == _HOST:
        good = _reachable(host, port or 443)
        if good:
            return good
    return _ORIG_GAI(host, port, *args, **kwargs)


socket.getaddrinfo = _pin_getaddrinfo

RETRIES = 3  # set from --retries in main()


def _call(url: str, payload: dict | None, label: str, timeout: int) -> dict:
    """One API round trip, retried on throttling / 5xx / network blips.

    A task that is already running costs a generation; a transient 503 on a
    poll should not throw that away.
    """
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Authorization": "Bearer " + token()}
    if payload is not None:
        headers["Content-Type"] = "application/json"
        headers["X-DashScope-Async"] = "enable"
    for attempt in range(1, RETRIES + 1):
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code in RETRY_STATUS and attempt < RETRIES:
                wait = 4 * attempt
                print(f"  [{label}] HTTP {e.code}, retry {attempt}/{RETRIES - 1} in {wait}s")
                time.sleep(wait)
                continue
            sys.exit(f"Error {e.code} {label}: {body[:800]}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < RETRIES:
                wait = 4 * attempt
                print(f"  [{label}] network error ({e}), retry {attempt}/{RETRIES - 1} in {wait}s")
                time.sleep(wait)
                continue
            sys.exit(f"Network error {label}: {e}")


def post(url: str, payload: dict) -> dict:
    return _call(url, payload, "submitting task", timeout=120)


def get(url: str) -> dict:
    return _call(url, None, "polling", timeout=60)


def data_url(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f"data:{mime};base64,{b64}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", action="append", default=None,
                    help="reference image as base64 (no public URL needed); repeat for Image 2..n "
                         "(order in --image flags = order in input.media = 'Image N' in the prompt)")
    ap.add_argument("--media-type", default="reference_image",
                    choices=["reference_image", "first_frame", "last_frame"])
    ap.add_argument("--prompt", default=None)
    ap.add_argument("--prompt-file", default=None)
    ap.add_argument("--model", default="wan3.0-video")
    ap.add_argument("--duration", default="5",
                    help='2-30 seconds, -1 for smart, or "auto" to omit the field — Wan 2.2 '
                         'accepts only its fixed 5 s and rejects any duration it is sent')
    ap.add_argument("--resolution", default="720P", choices=["480P", "720P", "1080P"])
    ap.add_argument("--ratio", default="16:9")
    ap.add_argument("--size", help='exact WxH as the API spells it ("832*480"). Wan 2.2 prices '
                                   '480P at $0.02/s and 1080P at $0.10/s, and ignores '
                                   'resolution= for some models — pass this to be sure')
    ap.add_argument("--audio", dest="audio", action="store_true", default=True)
    ap.add_argument("--no-audio", dest="audio", action="store_false")
    ap.add_argument("--prompt-extend", action="store_true", default=False,
                    help="let an LLM rewrite the prompt (default off: keeps the prompt verbatim)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out", default="qwen_clip.mp4")
    ap.add_argument("--poll", type=int, default=15, help="seconds between status checks")
    ap.add_argument("--retries", type=int, default=3,
                    help="retry a throttled/5xx/network API call this many times (default 3)")
    ap.add_argument("--dry-run", action="store_true", help="print the payload, send nothing")
    args = ap.parse_args()
    global RETRIES
    RETRIES = max(1, args.retries)

    prompt = args.prompt
    if args.prompt_file:
        with open(args.prompt_file) as f:
            prompt = f.read().strip()
    if not prompt:
        sys.exit("Error: --prompt or --prompt-file is required")
    for p in args.image or []:
        if not os.path.exists(p):
            sys.exit(f"Error: image not found: {p}")

    payload = {
        "model": args.model,
        "input": {"prompt": prompt},
        "parameters": {
            "resolution": args.resolution,
            "ratio": args.ratio,
            "audio": args.audio,
            "prompt_extend": args.prompt_extend,
        },
    }
    # "auto" leaves duration out entirely: Wan 2.2's API rejects the field
    # ("duration customization is not supported") and always returns its fixed 5 s.
    if str(args.duration).lower() not in ("auto", ""):
        payload["parameters"]["duration"] = int(args.duration)
    if args.size:
        payload["parameters"]["size"] = args.size
        payload["parameters"].pop("resolution", None)
        payload["parameters"].pop("ratio", None)
    if args.seed is not None:
        payload["parameters"]["seed"] = args.seed
    if args.image:
        payload["input"]["media"] = [
            {"type": args.media_type, "url": data_url(p)} for p in args.image
        ]

    if args.dry_run:
        shown = dict(payload)
        shown["input"] = {k: (v if k != "media" else
                              [{"type": m["type"], "url": m["url"][:60] + "...(base64)"}
                               for m in v]) for k, v in payload["input"].items()}
        print(json.dumps(shown, indent=2)[:2000])
        print(f"payload bytes: {len(json.dumps(payload))}")
        return

    t0 = time.time()
    resp = post(CREATE, payload)
    task_id = resp.get("output", {}).get("task_id")
    if not task_id:
        sys.exit(f"Error: no task_id in response: {json.dumps(resp)[:500]}")
    print(f"task_id: {task_id}  (model {args.model}, {args.duration}s, {args.resolution}, {args.ratio})")

    status = "PENDING"
    while status in ("PENDING", "RUNNING"):
        time.sleep(args.poll)
        r = get(TASK + task_id)
        out = r.get("output", {})
        status = out.get("task_status", "UNKNOWN")
        print(f"  [{time.time() - t0:6.1f}s] {status}"
              + (f"  {out.get('message', '')}" if out.get("message") else ""))
        if status == "SUCCEEDED":
            url = out.get("video_url")
            usage = r.get("usage", {})
            with urllib.request.urlopen(url, timeout=300) as v, open(args.out, "wb") as f:
                f.write(v.read())
            print(f"usage: {json.dumps(usage)}")
            print(f"wrote: {args.out}  ({time.time() - t0:.0f}s wall clock)")
            return
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            sys.exit(f"Task {status}: {out.get('code')} - {out.get('message')}")

    sys.exit(f"Unexpected final status: {status}")


if __name__ == "__main__":
    main()
