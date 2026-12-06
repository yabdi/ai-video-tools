#!/usr/bin/env python3
"""plan.py — turn shots.tsv + the song grid into the segment plan build.sh executes.

Writes cuts.tsv (one row per shot: shot, start frame, frames) and segs.plan.tsv (one row
per encoded segment: clip, source offset, frames, punch, name). It refuses rather than
guesses when the shot list and the song disagree by more than a bar — a plan that is a
few seconds short quietly cuts the ending off the music.

Data it reads:

    build.conf   song= bpm= phase= beats_per_bar= split_bars= punch= fps= size=
    beats.conf   bpm= phase= bar= duration=            (written by aiv-beats)
    shots.tsv    <shot> TAB <bars>                    (one row per cut, in order)
"""
import os
import re
import subprocess
import sys

FPS_DEFAULT = 30


def conf(key, default=None):
    path = "build.conf"
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return re.sub(r"\s+#.*$", "", v).strip()
    return default


def beats():
    d = {}
    if os.path.exists("beats.conf"):
        for line in open("beats.conf"):
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def die(msg):
    print(f"plan: {msg}", file=sys.stderr)
    sys.exit(1)


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        die(f"cannot read the duration of {path}")


def main():
    bc = beats()
    song = conf("song")
    if not song:
        die("build.conf has no song= — point it at the track this cut is built on")
    if not os.path.exists(song):
        die(f"no such song: {song}")

    bpm = conf("bpm") or bc.get("bpm")
    phase = conf("phase") or bc.get("phase")
    if not bpm or not phase:
        die("no grid — run `aiv-beats` (it writes beats.conf), or put bpm=/phase= in build.conf")

    bpm = float(bpm)
    phase = float(phase)
    bpb = int(conf("beats_per_bar") or bc.get("beats_per_bar") or 4)
    split_bars = float(conf("split_bars", 2))
    punch = float(conf("punch", 0.85))
    fps = int(conf("fps", FPS_DEFAULT))

    bar = 60.0 / bpm * bpb
    duration = probe_duration(song)

    if not os.path.exists("shots.tsv"):
        die("no shots.tsv — one row per cut: <shot> TAB <bars>")

    shots = []
    for n, line in enumerate(open("shots.tsv"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t") if "\t" in line else line.split()
        if len(parts) < 2:
            die(f"shots.tsv line {n}: expected <shot> TAB <bars>, got {line!r}")
        shot, bars = parts[0], float(parts[1])
        clip = f"clips/{shot}.mp4"
        if not os.path.exists(clip):
            die(f"{clip} is missing — render it first (aiv-render-all), or fix shots.tsv")
        shots.append((shot, bars, clip))

    if not shots:
        die("shots.tsv lists no shots")

    # ---- cut times: 0 at the head, then every shot's bars from the first downbeat -----
    times = [0.0]
    t = phase
    for _, bars, _ in shots:
        t += bars * bar
        times.append(t)
    planned = times[-1]
    if abs(planned - duration) > bar:
        die(f"shots.tsv adds up to {planned:.2f} s but {song} is {duration:.2f} s "
            f"(bar {bar:.3f} s) — {int(round((duration - planned) / bar)):+d} bars out. "
            f"Fix the bar counts, not the music.")
    if abs(planned - duration) > 0.05:
        print(f"plan: last shot absorbs {duration - planned:+.3f} s to land on the song end")
    times[-1] = duration

    frames = [round(x * fps) for x in times]

    # ---- one row per encoded segment: halves (or split_bars chunks) of each take -----
    rows = []
    seen = {}
    for i, (shot, bars, clip) in enumerate(shots):
        n_total = frames[i + 1] - frames[i]
        seg_frames = max(1, round(split_bars * bar * fps))
        nsegs = max(1, round(n_total / seg_frames))
        per = n_total // nsegs
        clip_dur = probe_duration(clip)
        offset = 0.20 if clip_dur >= n_total / fps + 0.25 else 0.0
        if clip_dur < n_total / fps - 0.02:
            print(f"plan: {shot} is {clip_dur:.2f} s for {n_total / fps:.2f} s of cut — "
                  f"the tail is cloned to fill", file=sys.stderr)
        for k in range(nsegs):
            n = per if k < nsegs - 1 else n_total - per * (nsegs - 1)
            src = offset + (k * per) / fps
            name = f"{len(seen) + 1:02d}-{shot}" + ("" if nsegs == 1 else f"{chr(97 + k)}")
            rows.append((clip, src, n, 1 if (k % 2 and punch > 0) else 0, name))
        seen[shot] = n_total

    with open("cuts.tsv", "w") as f:
        f.write("# shot\tstart_frame\tframes\n")
        for i, (shot, _, _) in enumerate(shots):
            f.write(f"{shot}\t{frames[i]}\t{frames[i + 1] - frames[i]}\n")

    with open("segs.plan.tsv", "w") as f:
        f.write("# clip\tsrc_start\tframes\tpunch\tname\n")
        for clip, src, n, p, name in rows:
            f.write(f"{clip}\t{src:.3f}\t{n}\t{p}\t{name}\n")

    print(f"plan: {len(shots)} shots, {len(rows)} segments, {bar:.4f} s/bar, "
          f"{duration:.2f} s of song")


if __name__ == "__main__":
    main()
