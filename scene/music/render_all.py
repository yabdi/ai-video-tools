#!/usr/bin/env python3
"""render_all.py — render every take a music cut needs, N at a time, resuming.

    aiv-render-all                     # every shot missing or too short, 8 at a time
    aiv-render-all -j 4                # fewer in flight (the queue is the limit)
    aiv-render-all --shot s07 --force  # one take, even though it exists
    aiv-render-all --check             # what would be rendered, no calls

Why this exists next to aiv-render: a music video is 30–50 takes, and one at a time at
2–7 minutes each is an afternoon. This runs a pool, logs per shot, retries a transient
failure, and — the part that matters — checks the file that landed. A take can arrive
truncated (4.6 s where 8 s was asked); a frame sheet will not tell you, so each output's
duration is probed before it counts as done.
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("AIV_REPO") or os.path.dirname(os.path.dirname(HERE))
PY = os.environ.get("AIV_PY") or sys.executable


def conf(key, default=None):
    if os.path.exists("build.conf"):
        for line in open("build.conf"):
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return re.sub(r"\s+#.*$", "", v).strip()
    return default


def shots():
    """[(shot, take_seconds or None)] — shots.tsv may carry a third column overrides."""
    rows = []
    for line in open("shots.tsv"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t") if "\t" in line else line.split()
        secs = float(parts[2]) if len(parts) > 2 else None
        rows.append((parts[0], secs))
    return rows


def refs_for(shot):
    if not os.path.exists("refs.tsv"):
        return []
    for line in open("refs.tsv"):
        parts = line.rstrip("\n").split("\t")
        if parts and parts[0] == shot:
            return parts[1].split() if len(parts) > 1 else []
    return []


def price(model, res):
    """USD per second from lib/prices.tsv (a dated snapshot), or 0.0 when unknown."""
    path = os.path.join(REPO, "lib", "prices.tsv")
    try:
        for line in open(path):
            if line.startswith("#") or not line.strip():
                continue
            m, r, usd = line.rstrip("\n").split("\t")[:3]
            if m == model and r == res:
                return float(usd)
    except FileNotFoundError:
        pass
    return 0.0


def pick_model(conf_model, conf_res, refs):
    """auto: the cheapest model that can hold the shot.

    Wan 2.2 is $0.02/s at 480P but takes ONE image, as a first frame — it cannot hold
    several reference faces, so a shot with more than one plate stays on Wan 3.0.
    """
    if conf_model and conf_model != "auto":
        return conf_model, conf_res
    if refs:
        # a plate is an identity reference, not a first frame: Wan 2.2's i2v would
        # animate the studio plate instead of holding the face, so reference work stays
        # on Wan 3.0's reference images
        return "wan3.0-video", conf_res
    return "wan2.2-t2v-plus", "480P"


def probe(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip())
    except (ValueError, subprocess.TimeoutExpired):
        return 0.0


def good(path, need):
    return os.path.getsize(path) >= 100_000 and probe(path) >= need - 0.15


def render(shot, duration, resolution, ratio, model):
    out = f"clips/{shot}.mp4"
    need = float(duration)
    if good(out, need):
        return shot, True, "present"

    args = [PY, f"{REPO}/tools/generate.py"]
    for plate in refs_for(shot):
        args += ["--image", plate]
    args += ["--model", model, "--prompt-file", f"prompts/{shot}.txt",
             "--duration", str(duration), "--resolution", resolution,
             "--ratio", ratio, "--no-audio", "--out", out,
             "--poll", "10", "--retries", "5"]

    log = f"logs/render-{shot}.log"
    for attempt in (1, 2, 3):
        with open(log, "a") as lf:
            lf.write(f"\n==== attempt {attempt} {time.strftime('%H:%M:%S')} ====\n")
            rc = subprocess.run(args, stdout=lf, stderr=subprocess.STDOUT,
                                timeout=2400).returncode
        if rc == 0 and good(out, need):
            return shot, True, f"ok (attempt {attempt})"
        time.sleep(20)
    return shot, False, "failed"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-j", "--jobs", type=int, default=int(conf("jobs", 8)))
    ap.add_argument("--shot", action="append", help="only this shot (repeatable)")
    ap.add_argument("--force", action="store_true", help="re-render even if present")
    ap.add_argument("--check", action="store_true", help="list the plan, render nothing")
    args = ap.parse_args()

    duration = conf("duration", 8)
    resolution = conf("resolution", "720P")
    ratio = conf("ratio", "16:9")
    model_conf = conf("model", "auto")
    res_conf = conf("resolution", "720P")
    need = float(duration)
    table = dict(shots())
    todo = [s for s, _ in shots() if not args.shot or s in args.shot]
    if not args.force:
        todo = [s for s in todo if not good(f"clips/{s}.mp4", table[s] or need)]

    if args.check:
        total = 0.0
        for s in todo:
            plates = refs_for(s)
            secs = table[s] or need
            m, r = pick_model(model_conf, res_conf, plates)
            # Wan 2.2 is fixed 5 s whatever is asked for, so that is what it bills
            billable = min(secs, 5) if m.startswith("wan2.2") else secs
            usd = price(m, r) * billable
            total += usd
            print(f"{s:10s} {secs:>4g}s  {m:28s} {r:5s} ≈${usd:.2f}  "
                  f"{' '.join(plates) or '(no references — text to video)'}")
        print(f"{len(todo)} to render, ≈${total:.2f} total")
        return
        return

    missing_prompts = [s for s in todo if not os.path.exists(f"prompts/{s}.txt")]
    if missing_prompts:
        for s in missing_prompts:
            print(f"render-all: no prompts/{s}.txt", file=sys.stderr)
        sys.exit(f"render-all: {len(missing_prompts)} shot(s) have no prompt — nothing queued")

    if not todo:
        print("render-all: every take is present and long enough")
        return

    os.makedirs("clips", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    print(f"render-all: {len(todo)} takes, {args.jobs} at a time, {ratio}")
    ok, bad = 0, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        jobs = {}
        for s in todo:
            m, r = pick_model(model_conf, res_conf, refs_for(s))
            jobs[s] = (m, r, table[s] or float(duration))
        est = sum(price(m, r) * (min(secs, 5) if m.startswith("wan2.2") else secs)
                  for m, r, secs in jobs.values())
        if est:
            print(f"render-all: estimate ≈${est:.2f} "
                  f"({len(jobs)} takes; lib/prices.tsv is a dated snapshot)")
        futs = {ex.submit(render, s, secs, r, ratio, m): s
                for s, (m, r, secs) in jobs.items()}
        for f in concurrent.futures.as_completed(futs):
            shot, fine, msg = f.result()
            print(f"[{time.strftime('%H:%M:%S')}] {shot}: {msg}")
            if fine:
                ok += 1
            else:
                bad.append(shot)
    print(f"render-all: {ok} ok, {len(bad)} failed" + (f" {bad}" if bad else ""))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
