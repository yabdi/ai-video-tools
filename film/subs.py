#!/usr/bin/env python3
"""Build the caption tracks for the 90 s cut (English and Korean) from the takes.

The film is 90 s: scene 2 (0-30 s, 7 shots) then scene 3 (30-90 s, twelve 5 s shots).
Almost every line is spoken at the top of its shot, so a line's film time is its shot's
start plus its position inside the take. Those positions are measured, not guessed:
each Korean take is transcribed once with word timestamps (cached in
logs/asr-<clip>.json) and hallucinated segments (rain, room tone) are dropped with the
same rules levels.py uses.

    .venv/bin/python subs.py                 # both tracks
    .venv/bin/python subs.py --lang en       # just the English track
    .venv/bin/python subs.py --burn          # also renders take-her-home-ko-en.mp4

The Korean track is the same procedure with the Korean text: the timing comes from the
take, the words are the line the take was generated from. It is what goes on YouTube —
never machine-translate the English SRT, because the timing belongs to the spoken words.
"""
import argparse
import json
import os
import re
import subprocess

HALLUCINATIONS = ("thank you for watching", "thanks for watching", "thank you.",
                  "字幕", "请订阅", "amara.org")

# (clip, film offset of the clip's t=0, english subtitle line(s), note)
# scene 2: shot starts 8.08 / 20.118 / 25.156; the scream take is trimmed to 0:4.95
# and delayed to 1.80 s, so its t=0 sits at 1.80.
LINES = [
    ("../../scene 2/voice-woman-ko.mp4",          1.80,  ["~Help! Somebody help me! Leave me alone!"], "alley"),
    # screamed line: whisper's word boundaries collapse, so the window is taken from the
    # film-level pass (the scream runs 8.84-11.52 s in the cut)
    ("../../scene 2/clips/s3-struggle-ko.mp4",    8.080, ["Help! Somebody help me! Leave me alone!"], "",
     (0.76, 3.44)),
    ("../../scene 2/clips/s6-shout-ko.mp4",      20.118, ["Get off her! The police are coming round the corner!"], ""),
    ("../../scene 2/clips/seg6-hug-ko.mp4",      25.156, ["Thank you. Thank you for saving me."], ""),
    # scene 3: shot k starts at 30 + 5(k-1)
    ("../../scene 3/clips/s1-alley-ko.mp4",      30.000, ["Come on. My cab's right here."], ""),
    ("../../scene 3/clips/s2-door-ko.mp4",       35.000, ["Get in out of the rain."], ""),
    ("../../scene 3/clips/s3-backseat-ko.mp4",   40.000, ["~Where to?", "West Eighty-Fourth."], ""),
    ("../../scene 3/clips/s4-driving-ko.mp4",    45.000, ["You're all right now."], ""),
    ("../../scene 3/clips/s6-stoop-ko.mp4",      55.000, ["This is me.", "I'll wait till you're inside."], ""),
    ("../../scene 3/clips/s7-door1b-ko.mp4",     60.000, ["Thank you. For all of it."], ""),
    ("../../scene 3/clips/s8-tea-ko.mp4",        65.000, ["Come in. You're soaked. I'll make you tea."], ""),
    ("../../scene 3/clips/s9-decline-ko.mp4",    70.000, ["That's kind of you. But I've got to get back to work."], ""),
    ("../../scene 3/clips/s10-hallway-ko.mp4",   75.000, ["Get some sleep."], ""),
]

# The same cues in Korean, in the same order — the lines the Korean takes were generated
# from. `~` marks an off-screen voice (italic), exactly as in the English list.
KO = [
    ["~도와주세요! 누가 좀 도와주세요! 놔두세요!"],
    ["도와주세요! 누가 좀 도와주세요! 놔두세요!"],
    ["그녀한테서 떨어져! 경찰이 벌써 오고 있어!"],
    ["고마워요. 구해 주셔서 고마워요."],
    ["이리 와요. 내 택시가 바로 여기 있어요."],
    ["비 맞지 말고 어서 타요."],
    ["~어디로 가시죠?", "웨스트 84번가요."],
    ["이제 괜찮아요."],
    ["저 여기예요.", "들어가실 때까지 여기 있을게요."],
    ["고마워요…… 이 모든 것에 대해서요."],
    ["들어오세요. 다 젖었잖아요. 차 끓여 드릴게요."],
    ["정말 고맙지만, 일하러 돌아가야 해요."],
    ["푹 쉬세요."],
]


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
        subprocess.run(["asr", clip, "--language", "ko", "--no-vad", "--words",
                        "--json", cache], check=True, capture_output=True)
    segs = [s for s in json.load(open(cache))["segments"] if s.get("words")]
    out = [(s["words"][0]["start"], s["words"][-1]["end"], s["text"].strip(),
            s.get("avg_logprob", 0)) for s in segs if not hallucinated(s)]
    # a screamed line fails the confidence filter by design: keep its timing anyway
    if not out:
        out = [(s["words"][0]["start"], s["words"][-1]["end"], s["text"].strip(),
                s.get("avg_logprob", 0)) for s in segs]
    return out


def fit(lines, english, clip):
    """Match measured spoken lines to the English subtitle lines (same order)."""
    if len(lines) == len(english):
        return [(a, b) for a, b, _, _ in lines]
    if not lines:
        raise SystemExit("no speech found in %s" % clip)
    a, b = lines[0][0], lines[-1][1]
    if len(english) == 1:
        return [(a, b)]
    # whisper merged the two sentences into one segment: split on the largest gap
    ws = []
    for x in lines:
        ws.append((x[0], x[1]))
    total = b - a
    weights = [len(t.lstrip('~')) for t in english]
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


TRACKS = {"en": ("take-her-home-en.srt", lambda i: LINES[i][2]),
          "ko": ("take-her-home-ko.srt", lambda i: KO[i])}


def build(lang):
    """Every cue for one language, in film order."""
    texts = TRACKS[lang][1]
    cues = []
    print("%-10s %-8s %-8s %s" % ("film", "dur", "source", lang))
    for i, entry in enumerate(LINES):
        clip, off, english, note = entry[:4]
        lines = texts(i)
        override = entry[4] if len(entry) > 4 else None
        if not os.path.exists(clip):
            raise SystemExit("missing Korean take: " + clip)
        windows = [override] if override else fit(words_of(clip), lines, clip)
        for (a, b), text in zip(windows, lines):
            start = off + max(0.0, a - 0.10)   # never before the cut
            end = min(89.98, off + b + 0.45)
            if end - start < 1.2:
                end = start + 1.2
            if text.startswith("~"):               # tilde = off-screen voice: italics
                text = "<i>%s</i>" % text[1:]
            cues.append([start, end, text])
            print("%-10s %-8s %-8s %s" % ("%.2f" % start, "%.2f" % (end - start),
                                          os.path.basename(clip)[:8], text))

    cues.sort()
    for i in range(len(cues) - 1):                       # never overlap the next cue
        if cues[i][1] > cues[i + 1][0] - 0.04:
            cues[i][1] = max(cues[i][0] + 0.8, cues[i + 1][0] - 0.04)
    return cues


def write(cues, lang):
    name = TRACKS[lang][0]
    srt = os.path.abspath("../08_deliverables/subtitles/" + name)
    os.makedirs(os.path.dirname(srt), exist_ok=True)
    with open(srt, "w") as f:
        for i, (a, b, text) in enumerate(cues, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, srt_time(a), srt_time(b), text))
    print("\nwrote %s (%d cues)" % (srt, len(cues)))
    return srt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lang", choices=["en", "ko", "both"], default="both",
                    help="which track to build (default: both)")
    ap.add_argument("--burn", action="store_true", help="render take-her-home-ko-en.mp4")
    args = ap.parse_args()

    for lang in (["en", "ko"] if args.lang == "both" else [args.lang]):
        write(build(lang), lang)

    if args.burn:
        subprocess.run(["bash", "burn.sh"], check=True)


if __name__ == "__main__":
    main()
