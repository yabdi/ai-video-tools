#!/usr/bin/env python3
"""Synthesize the 60 s noir score for scene 3 — "Take Her Home".

Layers, timed to the picture (--arrive is the moment the cab stops at her stoop):
  rain     filtered noise bed, the whole film
  rumble   sub-city bed under everything
  drone    low D-minor cluster (D1/A1/D2), the alley and the cab
  pulse    soft cab heartbeat: the walk out, the door, the drive
  swell    low brass-like rise into the arrival, drops dead on the brake
  chord    warm D-minor add9 pad held from the arrival to the goodbye
  shimmer  high tremolo through the stoop and the 3B door, thinning out
  end      fades to rain alone, out at 59.4 s

Usage: make_score.py --out noir_score.wav --arrive 20.0 --dur 35.0
Output: 48 kHz 16-bit stereo WAV, peak ~-3 dBFS (pre-mix).
"""
import argparse
import wave

import numpy as np

SR = int(48000)
DUR = 60.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(11)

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


def partials(freq, length, amps, decay=None, seed=None):
    r = rng if seed is None else np.random.default_rng(seed)
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.zeros(n)
    for k, w in amps:
        ph = r.uniform(0, 2 * np.pi)
        s += w * np.sin(2 * np.pi * freq * k * tt + ph)
    if decay is not None:
        s *= np.exp(-tt / decay)
    return s


def main():
    global L, R
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="noir_score.wav")
    ap.add_argument("--arrive", type=float, default=20.0,
                    help="time the cab stops at the stoop (s)")
    ap.add_argument("--dur", type=float, default=60.0)
    a = ap.parse_args()
    dur, arrive = a.dur, a.arrive

    # --dur used to move only the envelopes: N, t, L and R were sized from a module-level
    # DUR = 60.0, so any other length raised "operands could not be broadcast". Rebind them
    # here, which is what scene/scores/episode.py has always done.
    global N, t, DUR
    DUR = float(dur)
    N = int(round(SR * DUR))
    t = np.arange(N) / SR
    L = np.zeros(N)
    R = np.zeros(N)

    # --- rain bed -------------------------------------------------------
    rain_l = band_noise(320, 9500, tilt=-0.15, seed=1)
    rain_r = band_noise(320, 9500, tilt=-0.15, seed=2)
    gust = 0.80 + 0.20 * np.sin(2 * np.pi * 0.08 * t + 0.7)
    rain_env = env_at(t, [(0, 0.0), (0.5, 1.0), (dur - 1.6, 0.95), (dur, 0.0)])
    L += rain_l * gust * rain_env * 0.26
    R += rain_r * gust * rain_env * 0.26

    # --- sub-city rumble ------------------------------------------------
    rumble = band_noise(30, 120, seed=3) * env_at(t, [(0, 0.0), (1.5, 1.0), (dur, 0.0)])
    add(rumble, 0, pan=0.0, gain=0.16)

    # --- low D-minor drone ---------------------------------------------
    drone_env = env_at(t, [(0, 0.0), (3.0, 1.0), (arrive, 0.85), (dur - 2, 0.5), (dur, 0.0)])
    for f, g in ((36.71, 0.50), (55.0, 0.34), (73.42, 0.20)):
        s = partials(f, dur, [(1, 1.0), (2, 0.3), (3, 0.12)])
        s *= drone_env * (0.75 + 0.25 * np.sin(2 * np.pi * 0.045 * t + f))
        add(s, 0, pan=0.0, gain=g * 0.15)

    # --- soft cab pulse: the walk, the door, the drive -------------------
    def thump(f0=57, decay=0.13):
        n = int(0.4 * SR)
        tt = np.arange(n) / SR
        pitch = f0 * np.exp(-tt * 6) + 27
        return np.sin(2 * np.pi * np.cumsum(pitch) / SR) * np.exp(-tt / decay)

    for bt in np.arange(0.6, arrive - 3.0, 0.86):
        add(thump(57, 0.12), bt, pan=0.0, gain=0.085)

    # --- rising swell into the arrival ---------------------------------
    n = int(4.0 * SR)
    tt = np.arange(n) / SR
    sw = np.zeros(n)
    for k, w in ((1, 1.0), (2, 0.5), (3, 0.28), (5, 0.12)):
        sw += w * np.sin(2 * np.pi * 41.2 * k * tt + rng.uniform(0, 6))
    sw *= (tt / 4.0) ** 2.0
    add(sw * 0.20, arrive - 4.0, pan=0.0)

    # --- warm D-minor add9 pad from the arrival to the goodbye ----------
    pad_len = min(24.0, dur - arrive)
    pad = np.zeros(int(pad_len * SR))
    tt = np.arange(len(pad)) / SR
    for f, amp in ((146.83, 1.0), (174.61, 0.7), (220.0, 0.55), (329.63, 0.28)):
        for k, w in ((1, 1.0), (2, 0.25), (3, 0.08)):
            pad += amp * w * np.sin(2 * np.pi * f * k * tt + rng.uniform(0, 6))
    pad *= env_at(tt, [(0, 0.0), (1.8, 1.0), (pad_len - 2.2, 0.85), (pad_len, 0.0)])
    add(pad * 0.055, arrive, pan=0.0)

    # --- high shimmer through the stoop and the 3B door -----------------
    n = int(min(24.0, dur - arrive - 1.0) * SR)
    if n > 0:
        tt = np.arange(n) / SR
        sh = np.zeros(n)
        for f in (880, 932, 1108, 1318):
            sh += np.sin(2 * np.pi * f * tt) * (
                0.5 + 0.5 * np.sin(2 * np.pi * (0.25 + f / 9000) * tt))
        sh_env = env_at(tt, [(0, 0.0), (2.0, 0.045), (n / SR - 1.6, 0.05), (n / SR, 0.0)])
        add(sh * sh_env, arrive + 12.0, pan=0.0, gain=0.5)

    # --- end: drop to rain alone ----------------------------------------
    fade = env_at(t, [(0, 1), (dur - 1.6, 1), (dur - 0.5, 0.30), (dur, 0.0)])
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
    print(f"wrote {a.out}  arrive {arrive:.2f}s  dur {dur:.2f}s  peak {20*np.log10(peak):.1f} dBFS")


if __name__ == "__main__":
    main()
