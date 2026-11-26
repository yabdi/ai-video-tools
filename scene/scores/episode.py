#!/usr/bin/env python3
"""Synthesize the scene-6 score — "The Long Way Round", ~150 s.

A warm, sparse, autumnal bed. Nothing heroic: this is two people agreeing to spend an
afternoon together.

  leaves   filtered noise, very quiet, the whole piece
  bed      low D/B-flat-ish string pad (D2, A2, F3, C4), slow
  pluck    a sparse plucked figure, D major add9 / B minor, one note at a time
  rise     soft swell into the bench (78 s)
  warm     pad opens: F3 and A3 join, the invitation
  lift     brighter voicing at 138 s ("All right"), held to the walk-out
  end      everything thins to the pad, out under the last frame

Usage: make_score.py --dur 152.4 --out score.wav
Output: 48 kHz 16-bit stereo WAV, peak ~-3.5 dBFS (pre-mix).
"""
import argparse
import wave

import numpy as np

SR = 48000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dur", type=float, default=152.0)
    ap.add_argument("--bench", type=float, default=78.0)
    ap.add_argument("--lift", type=float, default=138.0)
    ap.add_argument("--out", default="score.wav")
    a = ap.parse_args()

    N = int(SR * a.dur)
    t = np.arange(N) / SR
    L = np.zeros(N)
    R = np.zeros(N)

    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR)
        n = min(len(sig), N - i)
        if n <= 0:
            return
        gl = np.cos((pan + 1) * np.pi / 4) * gain
        gr = np.sin((pan + 1) * np.pi / 4) * gain
        L[i:i + n] += sig[:n] * gl
        R[i:i + n] += sig[:n] * gr

    def env(lo, hi, shape=2.0):
        """smooth trapezoid envelope over the whole bed length"""
        x = np.clip((t - lo) / max(hi - lo, 1e-6), 0, 1)
        return np.sin(np.pi * x) ** (1.0 / shape)

    def pad(freq, amp=1.0, vibrato=0.0015):
        v = 1 + vibrato * np.sin(2 * np.pi * 0.18 * t + freq)
        return amp * np.sin(2 * np.pi * freq * t * v)

    def pluck(freq, dur=2.6, amp=1.0):
        n = int(dur * SR)
        tt = np.arange(n) / SR
        s = (np.sin(2 * np.pi * freq * tt) * 1.0
             + 0.35 * np.sin(2 * np.pi * freq * 2 * tt)
             + 0.12 * np.sin(2 * np.pi * freq * 3 * tt))
        e = np.exp(-tt / 0.55) * (1 - np.exp(-tt / 0.006))
        return amp * s * e

    # ---- leaves / air bed ------------------------------------------------
    rng = np.random.default_rng(6)
    n = rng.normal(0, 1, N)
    X = np.fft.rfft(n)
    f = np.fft.rfftfreq(N, 1 / SR)
    mask = 1 / (1 + (f / 2600) ** 4) * 1 / (1 + (140 / np.maximum(f, 1e-9)) ** 4)
    air = np.fft.irfft(X * mask, N)
    air /= np.abs(air).max() or 1
    breathe = 0.55 + 0.45 * np.sin(2 * np.pi * 0.045 * t + 1.2)
    add(air * breathe * 0.10, 0.0, -0.15, 1.0)
    add(air * breathe * 0.10, 0.0, 0.15, 1.0)

    # ---- low bed: D2 A2 F3, very quiet, the whole piece -------------------
    for fr, amp, pan in ((73.42, 0.22, -0.2), (110.0, 0.15, 0.15), (174.61, 0.09, 0.0)):
        add(pad(fr, amp) * env(0.5, a.dur - 3.0, 3.0), 0.0, pan, 1.0)

    # ---- the bench: the pad opens, F3 and A3 join ------------------------
    for fr, amp, pan in ((220.0, 0.10, -0.25), (261.63, 0.07, 0.25)):
        add(pad(fr, amp) * env(a.bench - 6.0, a.lift - 2.0, 2.5), 0.0, pan, 1.0)

    # ---- the lift at "All right": a brighter voicing, held ----------------
    for fr, amp, pan in ((293.66, 0.10, -0.3), (369.99, 0.07, 0.3), (440.0, 0.05, 0.0)):
        add(pad(fr, amp) * env(a.lift - 2.0, a.dur - 1.5, 2.0), 0.0, pan, 1.0)

    # ---- plucked figure: sparse, D major add9 / B minor ------------------
    # (time, midi) — one note at a time, never a melody, just a pulse
    D, E, Fs, A, B, Cs = 62, 64, 66, 69, 71, 73
    beats = []
    step = 4.6
    seq = [D + 12, A, Fs + 12, E, B, A, D + 12, Cs]
    t0 = 4.0
    i = 0
    while t0 < a.dur - 6.0:
        midi = seq[i % len(seq)]
        # thin out under the invitation so the lines carry
        if not (a.lift - 4 < t0 < a.lift + 2):
            beats.append((t0, midi, 0.055 if t0 > a.bench else 0.04))
        t0 += step
        i += 1
    for when, midi, amp in beats:
        fr = 440.0 * 2 ** ((midi - 69) / 12)
        add(pluck(fr, amp=amp), when, 0.0, 1.0)

    # ---- gentle high shimmer after the bench -----------------------------
    shim = np.sin(2 * np.pi * 1318.5 * t) * (
        1 + 0.35 * np.sin(2 * np.pi * 5.2 * t)) * env(a.bench, a.dur - 4.0, 2.4)
    add(shim * 0.012, 0.0, 0.35, 1.0)

    # ---- master ----------------------------------------------------------
    mix = np.stack([L, R], axis=1)
    peak = np.abs(mix).max()
    if peak:
        mix = mix / peak * 10 ** (-3.5 / 20)
    fade = int(0.6 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-int(1.4 * SR):] *= np.linspace(1, 0, int(1.4 * SR))[:, None]
    with wave.open(a.out, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print(f"wrote {a.out}  {a.dur:.1f}s  peak -3.5 dBFS")


if __name__ == "__main__":
    main()
