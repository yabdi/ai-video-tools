#!/usr/bin/env python3
"""Synthesize the scene-01 score — warm, intimate, no percussion.

Same approach as the film's `scene 4/make_score.py`: everything is generated in
numpy, so it costs nothing and needs no API.

Layers:
  air    very quiet room air through the whole piece
  floor  low F1/C2 foundation, breathing
  rhodes slow Fmaj7 - Dm9 - Bbmaj7 - Fmaj9 - Fmaj7, one chord every ~7 s
  bass   one soft upright note under each chord
  shimmer one high, quiet bell when the glasses come off

Usage: make_score.py --out score.wav --dur 30
Output: 48 kHz 16-bit stereo WAV, peak ~-3 dBFS (pre-mix).
"""
import argparse
import wave

import numpy as np

SR = 48000


def note(freq, length, amps=((1, 1.0), (2, 0.28), (3, 0.10), (4, 0.05)),
         decay=2.4, attack=0.012, seed=0):
    r = np.random.default_rng(seed)
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.zeros(n)
    for k, w in amps:
        s += w * np.sin(2 * np.pi * freq * k * tt + r.uniform(0, 2 * np.pi))
    s *= np.clip(tt / attack, 0, 1) * np.exp(-tt / decay)
    return s


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def band_noise(lo, hi, n, seed=0):
    r = np.random.default_rng(seed)
    x = r.normal(0, 1, n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    mask = 1.0 / (1.0 + (f / max(hi, 1)) ** 4)
    mask *= 1.0 / (1.0 + (max(lo, 1) / np.maximum(f, 1e-9)) ** 4)
    y = np.fft.irfft(X * mask, n)
    return y / (np.abs(y).max() or 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="score.wav")
    ap.add_argument("--dur", type=float, default=28.4)
    ap.add_argument("--glasses", type=float, default=14.6,
                    help="seconds at which the glasses come off (the bell)")
    a = ap.parse_args()

    dur = a.dur
    n = int(dur * SR)
    t = np.arange(n) / SR
    L = np.zeros(n)
    R = np.zeros(n)

    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR)
        m = min(len(sig), n - i)
        if m <= 0:
            return
        gl = np.cos((pan + 1) * np.pi / 4) * gain
        gr = np.sin((pan + 1) * np.pi / 4) * gain
        L[i:i + m] += sig[:m] * gl
        R[i:i + m] += sig[:m] * gr

    # room air
    env = np.interp(t, [0, 2, dur - 2.5, dur], [0, 1, 1, 0])
    L += band_noise(220, 5000, n, 11) * env * 0.030
    R += band_noise(220, 5000, n, 12) * env * 0.030

    # low floor, breathing gently
    for f, g in ((43.65, 0.50), (65.41, 0.30)):
        s = note(f, dur, amps=((1, 1.0), (2, 0.18)), decay=80.0, attack=2.0)
        s *= np.interp(t, [0, 5, dur - 5, dur], [0, 1, 0.6, 0]) * (0.9 + 0.1 * np.sin(2 * np.pi * 0.04 * t))
        add(s, 0, gain=g * 0.10)

    # Fmaj7 - Dm9 - Bbmaj7 - Fmaj9 - Fmaj7
    chords = [(1.0, (53, 57, 60, 64)), (8.0, (50, 53, 57, 60, 64)),
              (15.0, (58, 62, 65, 69)), (22.0, (53, 57, 60, 64, 67)),
              (26.0, (53, 57, 60, 64))]
    for i, (start, notes) in enumerate(chords):
        for j, m in enumerate(notes):
            leng = min(6.5, dur - start)
            if leng <= 0:
                continue
            s = note(midi(m), leng, decay=3.6, attack=0.02, seed=100 + i * 7 + j)
            add(s, start, pan=(-0.25 + 0.5 * j / max(1, len(notes) - 1)),
                gain=0.085 / (1 + j * 0.15))
        # one soft bass note per chord
        add(note(midi(notes[0] - 12), min(7.0, dur - start), decay=4.5, attack=0.03),
            start, pan=0.0, gain=0.11)

    # a single high bell when the glasses come off
    bell = note(midi(84), 3.5, amps=((1, 1.0), (2, 0.4), (3, 0.15)), decay=1.6, attack=0.004)
    add(bell, a.glasses, pan=0.15, gain=0.06)

    # tail fade so the last frame is silent
    fade = np.interp(t, [0, 1.5, dur - 2.0, dur], [0, 1, 1, 0])
    L *= fade
    R *= fade

    peak = max(np.abs(L).max(), np.abs(R).max()) or 1.0
    L, R = L / peak * 0.70, R / peak * 0.70   # ~-3 dBFS
    data = np.stack([L, R], axis=1)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((data * 32767).astype("<i2").tobytes())
    print(f"wrote {a.out} ({dur:.1f}s, 48 kHz stereo, peak -3 dBFS)")


if __name__ == "__main__":
    main()
