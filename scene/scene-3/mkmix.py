#!/usr/bin/env python3
"""Regenerate the mix graphs from the measured line windows.

    python3 mkmix.py      # mix-final.txt, mix-cn.txt, and mix-ko.txt once the takes exist

English and Mandarin windows are the measured values this scene was built on. The
Korean windows are read straight from logs/asr-<clip>.json (written by levels.py or by
the asr call below), so a Korean re-take cannot leave a duck window behind.
"""
import json
import os
import re
import subprocess

DUR = 60.0
EN = [(2.50,4.66),(8.48,10.06),(11.45,12.75),(13.33,15.07),(17.41,19.07),
      (27.51,30.31),(31.88,34.34),(36.70,39.42),(40.48,43.56),(44.70,46.06)]
CN = [(2.64,5.02),(7.90,10.10),(11.50,12.88),(12.96,14.90),(17.70,19.28),
      (27.46,30.12),(31.70,34.00),(36.36,39.84),(40.08,43.56),(44.70,46.24)]

# Korean: (clip, shot start in scene-3 time). Beats 05, 11, 12 are wordless and shared.
KO_TAKES = [("s1-alley-ko", 0), ("s2-door-ko", 5), ("s3-backseat-ko", 10),
            ("s4-driving-ko", 15), ("s6-stoop-ko", 25), ("s7-door1b-ko", 30),
            ("s8-tea-ko", 35), ("s9-decline-ko", 40), ("s10-hallway-ko", 45)]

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


def ko_segments(clip):
    cache = "logs/asr-%s.json" % clip
    if not os.path.exists(cache):
        subprocess.run(["asr", "clips/%s.mp4" % clip, "--language", "ko", "--no-vad",
                        "--words", "--json", cache], check=True, capture_output=True)
    segs = [s for s in json.load(open(cache))["segments"]
            if s.get("words") and not hallucinated(s)]
    return [(s["words"][0]["start"], s["words"][-1]["end"]) for s in segs]


def ko_windows():
    if any(not os.path.exists("clips/%s.mp4" % c) for c, _ in KO_TAKES):
        return []
    wins = []
    for clip, off in KO_TAKES:
        for a, b in ko_segments(clip):
            wins.append((off + a, off + b))
    return wins


KO = ko_windows()


def graph(wins, depth=0.72):
    ducks = "*".join(f"(1-{depth}*clip(min((t-{a:.2f})/0.35\\,({b:.2f}-t)/0.45)\\,0\\,1))" for a, b in wins)
    return ("[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,volume=1.25,afade=t=out:st=%.3f:d=0.04[b];\n"
            "[1:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.6,afade=t=out:st=%.3f:d=0.8,volume=0.30*%s:eval=frame[mus];\n"
            "[b][mus]amix=inputs=2:normalize=0:duration=longest,atrim=0:%.3f,volume=2.2,alimiter=limit=0.66:level=false[aout]\n"
            % (DUR, DUR-0.04, DUR, DUR-0.8, ducks, DUR))


open("mix-final.txt","w").write(graph(EN))
open("mix-cn.txt","w").write(graph(CN))
if KO:
    open("mix-ko.txt","w").write(graph(KO))
print("wrote mix-final.txt (%d windows) and mix-cn.txt (%d windows)%s"
      % (len(EN), len(CN), " and mix-ko.txt (%d windows)" % len(KO) if KO else ""))
