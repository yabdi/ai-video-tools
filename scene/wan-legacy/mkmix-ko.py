#!/usr/bin/env python3
"""Regenerate mix-ko.txt — the Korean cut's mix graph — from the measured line windows.

The English/Mandarin graphs (mix-final.txt / mix-cn.txt) are hand-written; the Korean
windows are measured from the Korean takes themselves so a re-take cannot leave a duck
window in the wrong place. Run after the Korean takes are in clips/:

    .venv/bin/python mkmix-ko.py
    ./build.sh ko

Line positions: the scream take is delayed to 1.80 s; shots start at the cumulative
clip durations (8.08 struggle, 20.118 shout, 25.156 hug).
"""
import json
import os
import re
import subprocess

DUR = 30.0
NATIVE_VOL = 1.22          # same native/scream balance as the English and Mandarin cuts
SCREAM_VOL = 0.91          # the Korean scream take arrives 4.8 LU under the English one
SCREAM_AT = 1.80
SCREAM_SRC = "voice-woman-ko.mp4"
TAKES = [
    ("clips/s3-struggle-ko.mp4", 8.080),
    ("clips/s6-shout-ko.mp4", 20.118),
    ("clips/seg6-hug-ko.mp4", 25.156),
]

HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org")


def hallucinated(seg):
    if seg.get("text", "").strip().lower() in HALLUCINATIONS:
        return True
    if seg.get("avg_logprob", 0) < -0.6:
        return True
    if seg.get("no_speech_prob", 0) > 0.6:
        return True
    return False


def span(clip):
    tag = re.sub(r"[^A-Za-z0-9._-]+", "-", os.path.basename(clip).rsplit(".", 1)[0])
    cache = "logs/asr-%s.json" % tag
    if not os.path.exists(cache):
        subprocess.run(["asr", clip, "--language", "ko", "--no-vad", "--words",
                        "--json", cache], check=True, capture_output=True)
    allsegs = [s for s in json.load(open(cache))["segments"] if s.get("words")]
    segs = [s for s in allsegs if not hallucinated(s)]
    # a screamed line legitimately fails the confidence filter: keep its timing anyway
    if not segs:
        segs = allsegs
    if not segs:
        raise SystemExit("no speech found in " + clip)
    return min(s["words"][0]["start"] for s in segs), max(s["words"][-1]["end"] for s in segs)


def main():
    wins = []
    for clip, off in TAKES:
        a, b = span(clip)
        wins.append((off + a, off + b))
    a, b = span(SCREAM_SRC)
    wins.append((SCREAM_AT - 0.15 + a, SCREAM_AT - 0.15 + b))
    wins.sort()

    ducks = "*".join(
        f"(1-0.72*clip(min((t-{a-0.2:.2f})/0.35\\,({b+0.4:.2f}-t)/0.45)\\,0\\,1))"
        for a, b in wins)
    # the shout is a roar over the alley: duck the score deeper, as in the English mix
    shout = [w for w in wins if w[0] >= 20.0][0]
    ducks = ducks.replace(
        f"(1-0.72*clip(min((t-{shout[0]-0.2:.2f})/0.35\\,({shout[1]+0.4:.2f}-t)/0.45)\\,0\\,1))",
        f"(1-0.88*clip(min((t-{shout[0]-0.2:.2f})/0.35\\,({shout[1]+0.4:.2f}-t)/0.45)\\,0\\,1))")

    graph = (
        "[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,volume=%.2f,afade=t=out:st=%.3f:d=0.03[b];\n"
        "[2:a]atrim=0:4.95,asetpts=PTS-STARTPTS,highpass=f=160,lowpass=f=7000,volume=%.2f,"
        "afade=t=in:st=0:d=0.04,afade=t=out:st=4.75:d=0.05,adelay=%d|%d[v];\n"
        "[1:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.4,afade=t=out:st=29.2:d=0.8,"
        "volume=0.30*%s:eval=frame[mus];\n"
        "[b][v][mus]amix=inputs=3:normalize=0:duration=longest,atrim=0:%.3f,"
        "alimiter=limit=0.85:level=false[aout]\n"
        % (DUR, NATIVE_VOL, DUR - 0.03, SCREAM_VOL, int(SCREAM_AT * 1000), int(SCREAM_AT * 1000),
           DUR, ducks, DUR))
    open("mix-ko.txt", "w").write(graph)
    print("wrote mix-ko.txt with %d duck windows:" % len(wins))
    for a, b in wins:
        print("  %.2f - %.2f" % (a, b))


if __name__ == "__main__":
    main()
