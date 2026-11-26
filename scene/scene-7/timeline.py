#!/usr/bin/env python3
"""Scene 6 timeline: measure every take, write beats.tsv + mix-final.txt (or the -cn pair).

One source of truth for beat length and duck windows:

  beats.tsv / beats-cn.tsv     shot, start, duration   (read by build.sh)
  mix-final.txt / mix-cn.txt   ffmpeg filter graph     (score ducked under every line)

Beat length = last spoken word + 0.35 s, clamped to [MIN, clip length]; a wordless
beat keeps its full 6 s. MiniMax returns ~6.58 s per "6 s" take, so trimming to the
speech keeps the scene from breathing dead air at every cut.

    python3 timeline.py            # English  (shots.txt)
    python3 timeline.py --lang cn  # Mandarin (shots-cn.txt), ASR in zh
    python3 timeline.py --print
"""
import json
import os
import subprocess
import sys

MIN_BEAT = 5.0
TAIL = 0.35
DEPTH = 0.72
GAIN = 2.45   # final mix gain; raise for a quieter cut (peaks move with it)

HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org", "谢谢观看", "感谢观看", "字幕由", "明镜与点点")


def parse_args():
    global GAIN
    lang = "en"
    print_only = False
    for a in sys.argv[1:]:
        if a.startswith("--gain="):
            GAIN = float(a.split("=", 1)[1])
        if a == "--lang":
            lang = "cn"
        elif a.startswith("--lang="):
            lang = a.split("=", 1)[1]
        elif a == "--print":
            print_only = True
    return lang, print_only


def shots(lang):
    path = "shots-cn.txt" if lang == "cn" else "shots.txt"
    out = []
    for line in open(path):
        line = line.strip()
        if line.startswith("file '"):
            p = line[len("file '"):-1]
            out.append((os.path.basename(p)[:-4], p))
    return out


def probe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def hallucinated(seg):
    if seg.get("text", "").strip().lower() in HALLUCINATIONS:
        return True
    if seg.get("avg_logprob", 0) < -0.6:
        return True
    if seg.get("no_speech_prob", 0) > 0.6:
        return True
    return False


def segments(name, path, asr_lang):
    cache = "logs/asr-%s.json" % name
    if not os.path.exists(cache):
        subprocess.run(["asr", path, "--language", asr_lang, "--no-vad", "--words",
                        "--json", cache], capture_output=True)
    if not os.path.exists(cache):
        return []
    try:
        segs = json.load(open(cache))["segments"]
    except Exception:
        return []
    return [s for s in segs if s.get("words") and not hallucinated(s)]


def main():
    lang, print_only = parse_args()
    asr_lang = "zh" if lang == "cn" else "en"
    beats_file = "beats-cn.tsv" if lang == "cn" else "beats.tsv"
    mix_file = "mix-cn.txt" if lang == "cn" else "mix-final.txt"

    rows = []
    t = 0.0
    for name, path in shots(lang):
        clip_dur = probe_dur(path)
        segs = segments(name, path, asr_lang)
        spans = [(s["words"][0]["start"], s["words"][-1]["end"]) for s in segs]
        if spans:
            dur = max(MIN_BEAT, min(clip_dur, spans[-1][1] + TAIL))
        else:
            dur = min(clip_dur, 6.0)
        rows.append((name, t, dur, spans))
        t += dur

    total = sum(r[2] for r in rows)
    print(f"{'shot':26s} {'start':>7s} {'dur':>6s}  speech")
    for name, start, dur, spans in rows:
        sp = " ".join(f"{a:.2f}-{b:.2f}" for a, b in spans) or "—"
        print(f"{name:26s} {start:7.2f} {dur:6.3f}  {sp}")
    print(f"TOTAL {total:.3f} s")

    if print_only:
        return

    with open(beats_file, "w") as f:
        for name, start, dur, _ in rows:
            f.write(f"{name}\t{start:.3f}\t{dur:.3f}\n")

    wins = [(st + a, st + b) for _, st, _, spans in rows for a, b in spans]
    ducks = "*".join(
        f"(1-{DEPTH}*clip(min((t-{a:.2f})/0.35\\,({b:.2f}-t)/0.45)\\,0\\,1))" for a, b in wins)
    graph = ("[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,volume=1.30,afade=t=out:st=%.3f:d=0.04[b];\n"
             "[1:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.8,afade=t=out:st=%.3f:d=1.0,volume=0.30*%s:eval=frame[mus];\n"
             "[b][mus]amix=inputs=2:normalize=0:duration=longest,atrim=0:%.3f,volume=%.2f,alimiter=limit=0.66:level=false[aout]\n"
             % (total, total - 0.04, total, total - 1.0, ducks, total, GAIN))
    open(mix_file, "w").write(graph)
    print(f"wrote {beats_file} ({len(rows)} beats) and {mix_file} ({len(wins)} duck windows)")


if __name__ == "__main__":
    main()
