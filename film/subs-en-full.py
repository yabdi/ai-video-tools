#!/usr/bin/env python3
"""Build the full 185 s English caption track from the English takes.

Each voiced beat is transcribed once with word timestamps (cached in logs/), and a
line's film time = its beat's offset + its position inside the take. Movements II-IV are
on the 5 s grid; movement I uses measured shot starts. Off-screen voices are `~`-prefixed
and italicised.

    .venv/bin/python subs-en-full.py              -> most-mornings-180s-en.srt
    .venv/bin/python subs-en-full.py --offset 3   -> the same cues shifted +3 s (credits cut)

The English track only — Mandarin/Korean get their own once those cuts are shot.
"""
import argparse
import json
import os
import re
import subprocess

HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org")

# (clip, film offset of the clip's t=0, [english subtitle lines], note[, fixed window])
LINES = [
    # movement I — measured shot starts (the scream take is trimmed + delayed to 1.80 s)
    ("../../scene 2/voice-woman.mp4",        1.80,   ["~Help! Somebody help me! Leave me alone!"], ""),
    ("../../scene 2/clips/s3-struggle-trim.mp4", 8.080,  ["Help! Somebody help me! Leave me alone!"], "",
     (0.76, 3.44)),   # scream: word boundaries collapse, window from the film-level pass
    ("../../scene 2/clips/s6-shout.mp4",    20.118,  ["Get off her! The police are coming round the corner!"], ""),
    ("../../scene 2/clips/seg6-hug.mp4",    25.156,  ["Thank you. Thank you for saving me."], ""),
    # movement II — shot k starts at 30 + 5(k-1)
    ("../../scene 3/clips/s1-alley.mp4",    30.000,  ["Come on. My cab's right here."], ""),
    ("../../scene 3/clips/s2-door.mp4",     35.000,  ["Get in out of the rain."], ""),
    ("../../scene 3/clips/s3-backseat.mp4", 40.000,  ["~Where to?", "West Eighty-Fourth."], ""),
    ("../../scene 3/clips/s4-driving.mp4",  45.000,  ["You're all right now."], ""),
    ("../../scene 3/clips/s6-stoop.mp4",    55.000,  ["This is me.", "I'll wait till you're inside."], ""),
    ("../../scene 3/clips/s7-door1b.mp4",   60.000,  ["Thank you. For all of it."], ""),
    ("../../scene 3/clips/s8-tea.mp4",      65.000,  ["Come in. You're soaked. I'll make you tea."], ""),
    ("../../scene 3/clips/s9-decline.mp4",  70.000,  ["That's kind of you. But I've got to get back to work."], ""),
    ("../../scene 3/clips/s10-hallway.mp4", 75.000,  ["Get some sleep."], ""),
    # movement III — shot k starts at 90 + 5(k-1)
    ("../../scene 4/clips/s4-order.mp4",   105.000,  ["Coffee. Black. To go.", "~Anything else?"], ""),
    ("../../scene 4/clips/s7-cross.mp4",   120.000,  ["Excuse me."], ""),
    ("../../scene 4/clips/s8-ask.mp4",     125.000,  ["Can I sit down? Just for a minute.", "Please."], ""),
    ("../../scene 4/clips/s9-sit.mp4",     130.000,  ["West Eighty-Fourth.", "You remembered."], ""),
    ("../../scene 4/clips/s10-names.mp4",  135.000,  ["Mina.", "Sal."], ""),
    ("../../scene 4/clips/s11-thanks.mp4", 140.000,  ["I never thanked you.", "You did."], ""),
    ("../../scene 4/clips/s12-talk.mp4",   145.000,  ["What's the book?", "Evvie Drake Starts Over."], ""),
    # movement IV — shot k starts at 150 + 5(k-1)
    ("../../scene 5/clips/s1-clock.mp4",   150.000,  ["It's about a chance encounter between two strangers. It has a beautiful ending."], ""),
    ("../../scene 5/clips/s2-go.mp4",      155.000,  ["I have to go. I'm late."], ""),
    ("../../scene 5/clips/s3-ask.mp4",     160.000,  ["Can I see you again?"], ""),
    ("../../scene 5/clips/s4-why.mp4",     165.000,  ["Why do you like it?", "Nobody asks anybody for anything. They just show up."], ""),
    ("../../scene 5/clips/s5-gift.mp4",    170.000,  ["You'll like how it ends."], ""),
    ("../../scene 5/clips/s7-smile.mp4",   180.000,  ["I'm here most mornings."], ""),
]

FILM_END = 184.98


def hallucinated(seg):
    text = seg.get("text", "").strip().lower()
    if text in HALLUCINATIONS:
        return True
    if seg.get("avg_logprob", 0) < -0.6:
        return True
    if seg.get("no_speech_prob", 0) > 0.6:
        return True
    return False


def words_of(clip):
    """First/last word times of every real spoken line in a clip."""
    tag = re.sub(r"[^A-Za-z0-9._-]+", "-", os.path.basename(clip).rsplit(".", 1)[0])
    cache = os.path.join("logs", "asr-%s.json" % tag)
    if not os.path.exists(cache):
        subprocess.run(["asr", clip, "--language", "en", "--no-vad", "--words",
                        "--json", cache], check=True, capture_output=True)
    segs = [s for s in json.load(open(cache))["segments"] if s.get("words")]
    out = [(s["words"][0]["start"], s["words"][-1]["end"], s["text"].strip(),
            s.get("avg_logprob", 0)) for s in segs if not hallucinated(s)]
    if not out:
        out = [(s["words"][0]["start"], s["words"][-1]["end"], s["text"].strip(),
                s.get("avg_logprob", 0)) for s in segs]
    return out


def fit(lines, english):
    if len(lines) == len(english):
        return [(a, b) for a, b, _, _ in lines]
    if not lines:
        raise SystemExit("no speech found for: %r" % english)
    a, b = lines[0][0], lines[-1][1]
    if len(english) == 1:
        return [(a, b)]
    total = b - a
    weights = [len(t.lstrip("~")) for t in english]
    span = sum(weights)
    cuts, acc = [], 0.0
    for w in weights[:-1]:
        acc += w / span * total
        cuts.append(a + acc)
    edges = [a] + cuts + [b]
    return [(edges[i], edges[i + 1]) for i in range(len(english))]


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def build(offset):
    cues = []
    for clip, off, english, note in [e[:4] for e in LINES]:
        entry = next((e for e in LINES if e[0] == clip and e[1] == off), None)
        override = entry[4] if len(entry) > 4 else None
        if not os.path.exists(clip):
            raise SystemExit("missing English take: " + clip)
        windows = [override] if override else fit(words_of(clip), english)
        for (a, b), text in zip(windows, english):
            start = offset + off + max(0.0, a - 0.10)
            end = min(FILM_END, offset + off + b + 0.45)
            if end - start < 1.2:
                end = start + 1.2
            if text.startswith("~"):
                text = "<i>%s</i>" % text[1:]
            cues.append([start, end, text])
            print("%-8s %-6s %s" % ("%.2f" % start, "%.2f" % (end - start), text))

    cues.sort()
    for i in range(len(cues) - 1):
        if cues[i][1] > cues[i + 1][0] - 0.04:
            cues[i][1] = max(cues[i][0] + 0.8, cues[i + 1][0] - 0.04)
    return cues


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offset", type=float, default=0.0,
                    help="shift every cue by this many seconds (3 for the credits cut)")
    a = ap.parse_args()

    cues = build(a.offset)
    name = ("most-mornings-credits-en.srt" if a.offset else "most-mornings-180s-en.srt")
    out = os.path.abspath("../08_deliverables/subtitles/" + name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        for i, (a, b, text) in enumerate(cues, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, srt_time(a), srt_time(b), text))
    print("\nwrote %s (%d cues)" % (out, len(cues)))


if __name__ == "__main__":
    main()
