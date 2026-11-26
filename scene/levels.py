#!/usr/bin/env python3
"""Measure the per-take gain table: every voiced clip in every shots*.txt in this
folder, measured on its loudest line, normalised to the target LUFS (capped).

Usage:
    aiv-levels            # print the table
    aiv-levels --write    # write gains.tsv, which the build reads

Target and cap are data: build.conf holds `target=` and `cap=` (defaults -15.5 and
3.5). The shot lists are discovered, so one script serves the grid scenes (en/cn/ko)
and the timeline scenes (en/cn) alike.

It transcribes each clip once (cached in logs/asr-<clip>.json) and measures the
loudest line with ebur128. Wordless clips are listed at 0 dB.
"""
import argparse
import json
import os
import re
import subprocess

def conf(key, default):
    """Read key=value from build.conf, so the numbers are per episode."""
    try:
        for line in open("build.conf"):
            if "=" in line and line.split("=", 1)[0].strip() == key:
                return line.split("=", 1)[1].strip()
    except FileNotFoundError:
        pass
    return default


TARGET = float(conf("target", -15.5))
CAP = float(conf("cap", 3.5))
SHOT_LISTS = sorted([p for p in os.listdir(".") if re.fullmatch(r"shots.*\.txt", p)],
                    key=lambda p: (p != "shots.txt", p))


def clips():
    seen = []
    for lst in SHOT_LISTS:
        if not os.path.exists(lst):
            continue
        for line in open(lst):
            m = re.match(r"file '([^']+)'", line.strip())
            if not m:
                continue
            path = m.group(1)
            name = os.path.basename(path)[:-4]
            if name not in [c[0] for c in seen]:
                seen.append((name, path))
    return seen


# Whisper invents stock phrases on rain, doors and room tone ("Thank you for
# watching.", "好"). A segment with a very poor log-prob or a mostly-no-speech
# probability is not dialogue, however confident the words look.
HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org")


def hallucinated(seg):
    text = seg.get("text", "").strip().lower()
    if text in HALLUCINATIONS:
        return True
    if seg.get("avg_logprob", 0) < -0.85:
        return True
    if seg.get("no_speech_prob", 0) > 0.6:
        return True
    return False


def lang_of(name):
    if name.endswith("-cn"):
        return "zh"
    if name.endswith("-ko"):
        return "ko"
    return "en"


def loud(path, a, b):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(a), "-to", str(b),
                          "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    vals = [l.split("I:")[1].split()[0] for l in out.splitlines()
            if l.strip().startswith("I:")]
    return float(vals[-1]) if vals else None


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip() or 5.0)


def rows():
    out = []
    for name, path in clips():
        j = f"logs/asr-{name}.json"
        if not os.path.exists(j):
            subprocess.run(["asr", path, "--language", lang_of(name), "--no-vad",
                            "--words", "--json", j], capture_output=True)
        segs = []
        if os.path.exists(j):
            segs = [s for s in json.load(open(j))["segments"]
                    if s.get("words") and not hallucinated(s)]
        if not segs:
            out.append((name, None, None, "no dialogue"))
            continue
        # the loudest LINE: measure a 1.2 s window at each segment, take the loudest.
        # A single syllable ("Sal.") is too short for an integrated measurement, so
        # every window is padded to 1.2 s and never runs past the clip.
        dur = probe_duration(path)
        best_lv, best_seg = None, None
        for seg in segs:
            a, b = seg["words"][0]["start"], seg["words"][-1]["end"]
            if b - a < 1.2:
                mid = (a + b) / 2
                a, b = max(0.0, mid - 0.6), min(dur, mid + 0.6)
                if b - a < 1.2:
                    a = max(0.0, b - 1.2)
            lv = loud(path, a, b)
            if lv is not None and (best_lv is None or lv > best_lv):
                best_lv, best_seg = lv, seg
        if best_lv is None:
            out.append((name, None, None, "no dialogue"))
            continue
        g = max(-CAP, min(CAP, TARGET - best_lv))
        out.append((name, g, best_lv, best_seg["text"][:38]))
    return out


def tsv(rs):
    """The data form the build reads: key<TAB>gain<TAB>note."""
    lines = ["# per-beat static gain, measured on the loudest spoken line",
             "# target %.1f LUFS, cap +/-%.1f dB — written by aiv-levels --write" % (TARGET, CAP)]
    for name, g, lv, txt in rs:
        if g is None:
            lines.append(f"{name}\t0dB\t{txt}")
        else:
            lines.append(f"{name}\t{g:+.1f}dB\tline {lv:.1f} LUFS  {txt}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="write gains.tsv")
    a = ap.parse_args()
    rs = rows()
    text = tsv(rs)
    if a.write:
        open("gains.tsv", "w").write(text + "\n")
        print("wrote gains.tsv with %d beats (target %.1f LUFS, cap %.1f dB)"
              % (len(rs), TARGET, CAP))
    else:
        print(text)


if __name__ == "__main__":
    main()
