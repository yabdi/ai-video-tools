#!/usr/bin/env python3
"""Quick audio forensics for a generated clip: RMS profile + transient peaks.

Usage: analyze_audio.py clip.mp4 [--from 0 --to 30]

Prints a per-0.5 s RMS table and the 10 sharpest energy rises (clang candidates).
The point is to find the dumpster strike and the loud/quiet structure of the take
before placing the score and the ducks.
"""
import argparse
import os
import subprocess
import tempfile
import wave

import numpy as np


def load_audio(path: str, sr: int = 48000) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav = tmp.name
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1",
             "-ar", str(sr), wav],
            check=True,
        )
        with wave.open(wav, "rb") as w:
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return data.astype(np.float32) / 32768.0
    finally:
        os.unlink(wav)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clip")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=None)
    a = ap.parse_args()

    sr = 48000
    x = load_audio(a.clip, sr)
    t1 = a.t1 or len(x) / sr
    i0, i1 = int(a.t0 * sr), int(t1 * sr)
    x = x[i0:i1]

    hop = int(0.5 * sr)
    n = len(x) // hop
    rms = np.array([np.sqrt(np.mean(x[k * hop:(k + 1) * hop] ** 2)) for k in range(n)])
    db = 20 * np.log10(np.maximum(rms, 1e-9))
    print("time(s)  RMS dB")
    for k, v in enumerate(db):
        print(f"{a.t0 + k * 0.5:6.2f}  {v:6.1f}")

    # transient detection on a 10 ms grid
    h = int(0.01 * sr)
    m = len(x) // h
    e = np.array([np.sqrt(np.mean(x[k * h:(k + 1) * h] ** 2)) for k in range(m)])
    edb = 20 * np.log10(np.maximum(e, 1e-9))
    rise = np.diff(edb, prepend=edb[0])
    idx = np.argsort(rise)[-10:][::-1]
    print("\ntop energy rises:")
    for k in idx:
        print(f"  {a.t0 + k * 0.01:7.2f}s  +{rise[k]:5.1f} dB  (abs {edb[k]:6.1f} dB)")


if __name__ == "__main__":
    main()
