#!/usr/bin/env python3
"""Build scene-01's sound bed keyed to the picture.

Breathing is only ever present where the scene is actually sexual. The first 14 s
(approach, kiss, robe) and the glasses-removal beat are silent underneath the score,
which is what the first mix got wrong.

Windows are (start, end, gain) in seconds on the 72 s timeline; each gets a short
fade so no layer starts or stops on a transient.

    .venv/bin/python mix_v3.py --out mix-v3.wav
"""
from __future__ import annotations

import argparse
import subprocess


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="mix-v3.wav")
    ap.add_argument("--score", default="score-v2.wav")
    ap.add_argument("--dur", type=float, default=72.03)
    a = ap.parse_args()

    # layer -> (file, [(start, end, gain), ...])
    #  s01-s03 approach/kiss/robe: SILENT.  s04 she above: faint.  s05-s06 oral: heavy.
    #  s07 glasses off: silent.  s08 kiss: faint.  s09-s12 penetration: heavy.
    #  s13-s14 oral on him: his heavy, hers soft.  s15 after: settling out.
    layers = {
        "her": ("sfx/breath-her.wav", [
            (14.3, 19.5, 0.30),
            (19.1, 29.0, 0.80),
            (33.4, 38.6, 0.28),
            (38.2, 57.7, 0.90),
            (57.3, 62.5, 0.35),
            (62.0, 67.3, 0.22),
            (66.8, 72.0, 0.10),
        ]),
        "him": ("sfx/breath-him.wav", [
            (38.2, 57.7, 0.55),
            (57.3, 67.3, 0.70),
            (66.8, 72.0, 0.12),
        ]),
        "intense": ("sfx/intense.wav", [
            (42.9, 57.7, 0.80),
        ]),
        "bed": ("sfx/bed.wav", [
            (42.9, 57.7, 0.50),
        ]),
    }

    inputs = ["-i", a.score]
    graphs, mixes = [], []
    idx = 1
    n = 0
    for name, (path, windows) in layers.items():
        inputs += ["-stream_loop", "-1", "-i", path]
        k = len(windows)
        # one input can only be read once: split it into one branch per window
        graphs.append(f"[{idx}:a]asplit={k}" + "".join(f"[{name}src{j}]" for j in range(k)))
        outs = []
        for j, (s, e, g) in enumerate(windows):
            n += 1
            lab = f"{name}{j}"
            outs.append(f"[{lab}]")
            length = e - s
            fade = min(0.6, length / 4)
            graphs.append(
                f"[{name}src{j}]atrim={s}:{e},asetpts=PTS-STARTPTS,"
                f"volume={g},afade=t=in:d={fade:.2f},"
                f"afade=t=out:st={length - fade:.2f}:d={fade:.2f},"
                f"adelay={int(s * 1000)}|{int(s * 1000)}[{lab}]"
            )
        mixes.append(outs)
        idx += 1

    flat = [o for outs in mixes for o in outs]
    graphs = [g for g in graphs if g]
    graph = ";".join(graphs) + ";" + f"[0:a]volume=1.10[sc];" + \
        f"[sc]{''.join(flat)}amix=inputs={len(flat) + 1}:normalize=0:duration=first," \
        f"alimiter=limit=0.85:level=false[a]"

    cmd = ["ffmpeg", "-v", "error", "-y", *inputs,
           "-filter_complex", graph, "-map", "[a]", "-ar", "48000", "-t", f"{a.dur}", a.out]
    subprocess.run(cmd, check=True)
    print(f"wrote {a.out} ({len(flat)} windows over {len(layers)} layers)")


if __name__ == "__main__":
    main()
