#!/usr/bin/env python3
"""Synthesize the 30 s noir score for the cab-driver rescue scene.

Layers, timed to the picture (--clang is the dumpster-strike time):
  rain       filtered noise bed, whole film
  drone      low sustained cluster (D1/A1/D2), whole film
  pulse      heartbeat thump early (0.4-6 s) and on the approach (clang-4 -> clang-0.6)
  swell      low brass-like swell rising clang-4 -> clang, drops dead at the clang
  clang      gong-like strike at --clang (under Wan's own dumpster hit)
  tension    high tremolo shimmer clang+0.5 -> clang+8
  end        fades to rain alone, out at 29.3 s

Usage: make_score.py --out noir_score.wav --clang 14.2
Output: 48 kHz 16-bit stereo WAV, peak ~-3 dBFS (pre-mix).
"""
import argparse
import wave

import numpy as np

SR = 48000
DUR = 30.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(7)

L = np.zeros(N)
R = np.zeros(N)


def add(sig, start, pan=0.0, gain=1.0):
    """Mix a mono signal at `start` seconds, constant-power pan (-1..1)."""
    i = int(start * SR)
    n = min(len(sig), N - i)
    if n <= 0:
        return
    gl = np.cos((pan + 1) * np.pi / 4) * gain
    gr = np.sin((pan + 1) * np.pi / 4) * gain
    L[i:i + n] += sig[:n] * gl
    R[i:i + n] += sig[:n] * gr


def band_noise(lo, hi, tilt=0.0, seed=0):
    r = np.random.default_rng(seed)
    x = r.normal(0, 1, N)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(N, 1 / SR)
    mask = 1.0 / (1.0 + (f / max(hi, 1)) ** 4)
    mask *= 1.0 / (1.0 + (max(lo, 1) / np.maximum(f, 1e-9)) ** 4)
    if tilt:
        mask *= (np.maximum(f, 20) / 200.0) ** tilt
    y = np.fft.irfft(X * mask, N)
    return y / (np.abs(y).max() or 1)


def env_at(tt, points):
    ts, vs = zip(*points)
    return np.interp(tt, ts, vs)


def partials(freq, length, amps, decay=None):
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.zeros(n)
    for k, w in amps:
        ph = rng.uniform(0, 2 * np.pi)
        s += w * np.sin(2 * np.pi * freq * k * tt + ph)
    if decay is not None:
        s *= np.exp(-tt / decay)
    return s


def main():
    global L, R
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="noir_score.wav")
    ap.add_argument("--clang", type=float, default=14.0, help="dumpster-strike time (s)")
    ap.add_argument("--shimmer", type=float, default=8.0, help="shimmer length after clang (s)")
    a = ap.parse_args()
    clang = a.clang

    # --- rain bed -------------------------------------------------------
    rain_l = band_noise(300, 9000, tilt=-0.15, seed=1)
    rain_r = band_noise(300, 9000, tilt=-0.15, seed=2)
    gust = 0.78 + 0.22 * np.sin(2 * np.pi * 0.07 * t + 1.3)
    rain_env = env_at(t, [(0, 0.0), (0.4, 1.0), (26.5, 0.95), (29.5, 0.35), (30, 0.0)])
    L += rain_l * gust * rain_env * 0.24
    R += rain_r * gust * rain_env * 0.24
    rumble = band_noise(30, 120, seed=3) * env_at(t, [(0, 0), (1, 1), (27, 0.8), (30, 0)])
    add(rumble, 0, pan=0.0, gain=0.18)

    # --- low drone ------------------------------------------------------
    drone_env = env_at(t, [(0, 0.0), (2.5, 1.0), (26, 0.9), (30, 0.0)])
    for f, g in ((36.71, 0.55), (55.0, 0.38), (73.42, 0.22)):
        s = partials(f, DUR, [(1, 1.0), (2, 0.3), (3, 0.12)])
        s *= drone_env * (0.75 + 0.25 * np.sin(2 * np.pi * 0.05 * t + f))
        add(s, 0, pan=0.0, gain=g * 0.17)

    # --- heartbeat ------------------------------------------------------
    def thump(f0=58, decay=0.14):
        n = int(0.5 * SR)
        tt = np.arange(n) / SR
        pitch = f0 * np.exp(-tt * 6) + 28
        return np.sin(2 * np.pi * np.cumsum(pitch) / SR) * np.exp(-tt / decay)

    for bt in np.arange(0.45, 6.0, 0.78):
        add(thump(58, 0.13), bt, pan=0.0, gain=0.10)
    for bt in np.arange(max(6.4, clang - 4.2), clang - 0.6, 0.62):
        add(thump(62, 0.12), bt, pan=0.0, gain=0.12)

    # --- rising swell into the clang ------------------------------------
    n = int(4.0 * SR)
    tt = np.arange(n) / SR
    sw = np.zeros(n)
    for k, w in ((1, 1.0), (2, 0.5), (3, 0.28), (5, 0.12)):
        sw += w * np.sin(2 * np.pi * 41.2 * k * tt + rng.uniform(0, 6))
    sw *= (tt / 4.0) ** 2.2
    add(sw * 0.22, clang - 4.0, pan=0.0, gain=1.0)

    # --- gong / dumpster strike -----------------------------------------
    def gong():
        n = int(3.4 * SR)
        tt = np.arange(n) / SR
        s = np.zeros(n)
        for f, d, amp in ((118, 1.9, 0.5), (233, 1.5, 0.3), (357, 1.1, 0.22),
                          (541, 0.8, 0.16), (842, 0.55, 0.1)):
            s += amp * np.sin(2 * np.pi * f * tt + rng.uniform(0, 6)) * np.exp(-tt / d)
        s *= np.minimum(1.0, tt / 0.004)
        return np.tanh(1.6 * s)

    add(gong(), clang, pan=0.05, gain=0.30)

    # --- tension shimmer after the strike -------------------------------
    n = int(min(a.shimmer, DUR - clang - 0.5) * SR)
    if n > 0:
        tt = np.arange(n) / SR
        sh = np.zeros(n)
        for f in (880, 932, 1108, 1318):
            sh += np.sin(2 * np.pi * f * tt) * (
                0.5 + 0.5 * np.sin(2 * np.pi * (0.3 + f / 9000) * tt))
        sh_env = env_at(tt, [(0, 0.0), (1.0, 0.05), (max(1.0, n / SR - 1.2), 0.055),
                             (n / SR, 0.0)])
        add(sh * sh_env, clang + 0.5, pan=0.0, gain=0.5)

    # --- end: drop to rain only -----------------------------------------
    fade = env_at(t, [(0, 1), (26.5, 1), (29.3, 0.18), (30, 0.0)])
    L *= fade
    R *= fade

    peak = max(np.abs(L).max(), np.abs(R).max()) or 1.0
    L = L / peak * 0.70
    R = R / peak * 0.70
    stereo = np.empty((N, 2), dtype=np.int16)
    stereo[:, 0] = np.clip(L, -1, 1) * 32767
    stereo[:, 1] = np.clip(R, -1, 1) * 32767
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())
    print(f"wrote {a.out}  clang {clang:.2f}s  peak {20*np.log10(peak):.1f} dBFS")


if __name__ == "__main__":
    main()
