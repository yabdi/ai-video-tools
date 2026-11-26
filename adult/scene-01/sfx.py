#!/usr/bin/env python3
"""Generate a sound-effect clip on Venice (/audio/queue -> /audio/retrieve)."""
import json, os, sys, time, urllib.error, urllib.request

BASE = "https://api.venice.ai/api/v1"

def key():
    p = os.path.expanduser("~/.config/venice/.env")
    for line in open(p):
        if line.startswith("VENICE_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("no VENICE_API_KEY")

def call(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            blob = r.read()
            return blob if r.headers.get("Content-Type", "").startswith("audio") else json.loads(blob)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")

prompt, out = sys.argv[1], sys.argv[2]
dur = int(sys.argv[3]) if len(sys.argv) > 3 else 10
model = "elevenlabs-sound-effects-v2"
q = call("/audio/queue", {"model": model, "prompt": prompt, "duration_seconds": dur})
qid = q.get("queue_id") or q.get("id") or (q.get("data") or {}).get("queue_id")
print("queued", qid, flush=True)
t0 = time.time()
while time.time() - t0 < 600:
    r = call("/audio/retrieve", {"model": model, "queue_id": qid})
    if isinstance(r, bytes):
        open(out, "wb").write(r); print("wrote", out, len(r), "bytes"); break
    url = r.get("download_url") or (r.get("data") or {}).get("download_url")
    if url:
        with urllib.request.urlopen(url, timeout=120) as f: open(out, "wb").write(f.read())
        print("wrote", out); break
    time.sleep(5)
    print("  waiting", int(time.time() - t0), flush=True)
