#!/usr/bin/env python3
"""Build caption tracks for scene 6 from the takes' word timings.

Cue windows come from the ASR word timestamps of the takes on disk (the same
`logs/asr-<clip>.json` files the mix uses); the text is the written line, never a
transcript of it. Both the original and the translation are laid on the same timeline,
so an `en` track on the Mandarin cut is a translation of the same beats at the same
moments.

    python3 subs.py --lang en              # English cut  -> .en.srt
    python3 subs.py --lang cn              # Mandarin cut -> .zh.srt + .en.srt
    python3 subs.py --lang cn --offset 3   # the titled masters (3 s card first)

Writes subtitles/most-mornings-episode-<n>-<cut>.<lang>.srt  (n from build.conf)
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkprompts_cn import LINES as ZH  # noqa: E402
# build.conf lives in the project folder (the prelude cd's there); aivconf is in lib/
sys.path.insert(0, os.path.join(os.environ.get("AIV_REPO", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")), "lib"))
from aivconf import conf  # noqa: E402

QUOTE = re.compile(r"[\"「](.+?)[\"」]")


def en_lines(beat):
    """The spoken lines of an English prompt, in order, without the speaker note."""
    path = os.path.join("prompts", "en", beat + ".txt")
    if not os.path.exists(path):
        return []
    para = [p for p in open(path).read().split("\n\n") if " says" in p]
    if not para:
        return []
    out = []
    for line in para[0].split("\n"):
        m = QUOTE.search(line)
        if m:
            out.append(m.group(1).strip())
    return out


def spans_of(clip):
    j = "logs/asr-%s.json" % clip
    if not os.path.exists(j):
        return []
    try:
        segs = json.load(open(j))["segments"]
    except Exception:
        return []
    return [(s["words"][0]["start"], s["words"][-1]["end"])
            for s in segs if s.get("words")]


def base_of(clip):
    return clip[:-3] if clip.endswith("-cn") else clip


def rows(beats_file, cut):
    """[(start, end, original, english)] on the scene timeline."""
    out = []
    for line in open(beats_file):
        clip, start, _dur = line.rstrip("\n").split("\t")
        base = base_of(clip)
        offset = float(start)
        en = en_lines(base)
        if cut == "cn":
            if base not in ZH:
                continue
            orig = [t for _w, _n, t in ZH[base]]
        else:
            if not en:
                continue
            orig, en = en, []
        sp = spans_of(clip)
        if not sp:
            continue
        if len(sp) == len(orig):
            pairs = list(zip(orig, (en or [""] * len(orig)), sp))
        else:
            pairs = [(" ".join(orig), " ".join(en), (sp[0][0], sp[-1][1]))]
        for a, b, (s0, s1) in pairs:
            out.append((offset + s0, offset + s1, a, b))
    return sorted(out)


def ts(sec):
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def write(path, rows, idx):
    n = 0
    with open(path, "w") as f:
        for a, b, orig, en in rows:
            text = (orig, en)[idx]
            if not text:
                continue
            n += 1
            f.write(f"{n}\n{ts(a)} --> {ts(max(a + 0.5, b))}\n{text}\n\n")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="cn", choices=["en", "cn"])
    ap.add_argument("--offset", type=float, default=0.0)
    args = ap.parse_args()

    cut = args.lang
    beats_file = "beats.tsv" if cut == "en" else "beats-cn.tsv"
    if not os.path.exists(beats_file):
        sys.exit(f"missing {beats_file} — run build.sh {cut} first")
    rs = rows(beats_file, cut)
    if not rs:
        sys.exit("no timings found — check logs/asr-*.json")
    if args.offset:
        rs = [(a + args.offset, b + args.offset, o, e) for a, b, o, e in rs]

    os.makedirs("subtitles", exist_ok=True)
    stem = f"subtitles/most-mornings-episode-{conf('episode')}-{cut}"
    if cut == "cn":
        n1 = write(stem + ".zh.srt", rs, 0)
        n2 = write(stem + ".en.srt", rs, 1)
        print(f"{n1} cues -> {stem}.zh.srt\n{n2} cues -> {stem}.en.srt")
    else:
        n1 = write(stem + ".en.srt", rs, 0)
        print(f"{n1} cues -> {stem}.en.srt")


if __name__ == "__main__":
    main()
