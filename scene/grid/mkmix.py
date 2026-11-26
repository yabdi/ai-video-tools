#!/usr/bin/env python3
"""Regenerate the mix graph from the measured line windows.

    python3 mkmix.py          # mix-final.txt (English), now
    python3 mkmix.py cn       # mix-cn.txt, once the Mandarin takes exist
    python3 mkmix.py ko       # mix-ko.txt, once the Korean takes exist

Every clip in that cut's shot list is transcribed once (cached in logs/asr-<clip>.json)
and each surviving line becomes a duck window, offset by the clip's position in the
5 s grid. Wordless beats produce no windows, so adding or re-taking one clip cannot
leave a window behind or move another: rerun this after any re-take.

The graph is the scene-3 house shape — native audio up, score down 72 % under every
line — with the multipliers this scene's loudness was measured at.
"""
import json
import os
import re
import subprocess
import sys

DUR = 60.0
SHOT_LEN = 5.0
DEPTH = 0.72
PAD = 0.12   # seconds of duck either side of a measured line
OUT_VOL = 1.95   # measured: -14 LUFS with limiter 0.75, room bed in the sum
LIMIT = 0.75
ROOM_GAIN = 1.0   # room_tone.wav is already at ~-41 LUFS: glue, not a sound

CUTS = {
    "en": ("shots.txt", "", "en", "mix-final.txt"),
    "cn": ("shots-cn.txt", "-cn", "zh", "mix-cn.txt"),
    "ko": ("shots-ko.txt", "-ko", "ko", "mix-ko.txt"),
}

# Whisper invents stock phrases over room tone and cutlery; a segment with a very
# poor log-prob or a mostly-no-speech body is not a line.
HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org")


def hallucinated(seg):
    if seg.get("text", "").strip().lower() in HALLUCINATIONS:
        return True
    if seg.get("avg_logprob", 0) < -0.85:
        return True
    if seg.get("no_speech_prob", 0) > 0.6:
        return True
    return False


def clip_lines(clip, lang):
    cache = "logs/asr-%s.json" % clip
    if not os.path.exists(cache):
        subprocess.run(["asr", "clips/%s.mp4" % clip, "--language", lang,
                        "--words", "--json", cache],
                       check=True, capture_output=True)
    segs = [s for s in json.load(open(cache))["segments"]
            if s.get("words") and not hallucinated(s)]
    return [(s["words"][0]["start"], s["words"][-1]["end"]) for s in segs]


def windows(cut):
    shots, suffix, lang, _ = CUTS[cut]
    if not os.path.exists(shots):
        return []
    names = [os.path.basename(m).replace(".mp4", "")
             for m in re.findall(r"file '([^']+)'", open(shots).read())]
    wins = []
    for i, name in enumerate(names):
        path = "clips/%s.mp4" % name
        if not os.path.exists(path):
            raise SystemExit("missing take: %s" % path)
        for a, b in clip_lines(name, lang):
            wins.append((i * SHOT_LEN + a, i * SHOT_LEN + b))
    return wins


def graph(wins):
    ducks = "*".join(
        f"(1-{DEPTH}*clip(min((t-{a - PAD:.2f})/0.35\\,({b + PAD:.2f}-t)/0.45)\\,0\\,1))"
        for a, b in sorted(wins))
    return ("[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,volume=1.25,afade=t=out:st=%.3f:d=0.04[b];\n"
            "[1:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.6,afade=t=out:st=%.3f:d=0.8,"
            "volume=0.34*%s:eval=frame[mus];\n"
            "[2:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,volume=%.2f[room];\n"
            "[b][mus][room]amix=inputs=3:normalize=0:duration=longest,atrim=0:%.3f,volume=%.2f,"
            "alimiter=limit=%.2f:level=false[aout]\n"
            % (DUR, DUR - 0.04, DUR, DUR - 0.8, ducks, DUR, ROOM_GAIN, DUR, OUT_VOL, LIMIT))


def main():
    cut = sys.argv[1] if len(sys.argv) > 1 else "en"
    if cut not in CUTS:
        raise SystemExit("usage: mkmix.py [en|cn|ko]")
    wins = windows(cut)
    if not wins:
        raise SystemExit("no line windows for cut %r" % cut)
    out = CUTS[cut][3]
    open(out, "w").write(graph(wins))
    print("wrote %s (%d windows: %s)" % (
        out, len(wins), ", ".join("%.2f-%.2f" % w for w in sorted(wins))))


if __name__ == "__main__":
    main()
