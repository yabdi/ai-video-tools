#!/usr/bin/env python3
"""Synthesize the 60 s morning score for scene 4 — "Most Mornings".

This is deliberately NOT the scene-2/3 noir pulse. No rain, no sub rumble, no cab
heartbeat: a quiet room, a warm Rhodes figure, an upright bass note under each chord,
one bell as she recognises him, and a brushed pulse that only starts once they are
sitting across from each other.

Layers, timed to the picture:
  air     very quiet room air, the whole scene
  floor   low F1/C2 foundation, breathing
  rhodes  five sparse chords at 1, 13, 25, 37, 49 s (Fmaj7 Dm9 Bbmaj7 Fmaj9 Csus)
  bass    one soft upright note under each chord
  bell    single high bell at 30.0 s — she crosses the room
  brush   brushed pulse from 35 s, under the conversation
  end     thins to the chord decay, out by 59.5 s

Usage: make_score.py --out diner_score.wav --dur 60.0
Output: 48 kHz 16-bit stereo WAV, peak ~-3 dBFS (pre-mix).
"""
import argparse
import wave

import numpy as np

SR = 48000
DUR = 60.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(4)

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


def note(freq, length, amps=((1, 1.0), (2, 0.28), (3, 0.10), (4, 0.05)),
         decay=2.4, attack=0.012, seed=0):
    """A soft, slightly electric-piano-ish tone: partials with a slow decay."""
    r = np.random.default_rng(seed)
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.zeros(n)
    for k, w in amps:
        s += w * np.sin(2 * np.pi * freq * k * tt + r.uniform(0, 2 * np.pi))
    a = np.clip(tt / attack, 0, 1)
    s *= a * np.exp(-tt / decay)
    return s


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def main():
    global L, R
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="diner_score.wav")
    ap.add_argument("--dur", type=float, default=60.0,
                    help="scene length in seconds")
    ap.add_argument("--cross", type=float, default=30.0,
                    help="the moment she starts walking over (s)")
    a = ap.parse_args()
    dur = a.dur
    cross = a.cross

    # --dur used to move only the envelopes: N, t, L and R were sized from a module-level
    # DUR = 60.0, so any other length raised "operands could not be broadcast". Rebind them
    # here, which is what scene/scores/episode.py has always done.
    global N, t, DUR
    DUR = float(dur)
    N = int(round(SR * DUR))
    t = np.arange(N) / SR
    L = np.zeros(N)
    R = np.zeros(N)

    # --- room air -------------------------------------------------------
    air_l = band_noise(200, 5200, tilt=-0.2, seed=1)
    air_r = band_noise(200, 5200, tilt=-0.2, seed=2)
    air_env = env_at(t, [(0, 0.0), (2.0, 1.0), (dur - 3.0, 1.0), (dur, 0.0)])
    L += air_l * air_env * 0.035
    R += air_r * air_env * 0.035

    # --- low floor: F1 + C2, breathing ----------------------------------
    floor_env = env_at(t, [(0, 0.0), (6.0, 1.0), (cross - 2, 0.75),
                           (cross + 4, 1.0), (dur - 6, 0.55), (dur, 0.0)])
    for f, g in ((43.65, 0.55), (65.41, 0.35)):
        s = note(f, dur, amps=((1, 1.0), (2, 0.18)), decay=90.0, attack=2.5)
        s *= floor_env * (0.85 + 0.15 * np.sin(2 * np.pi * 0.035 * t + f))
        add(s, 0, pan=0.0, gain=g * 0.10)

    # --- the Rhodes figure: five chords, one every 12 s ------------------
    # (start, MIDI notes) — Fmaj7, Dm9, Bbmaj7, Fmaj9, Csus4
    chords = [
        (1.0,  (53, 57, 60, 64)),
        (13.0, (50, 53, 57, 60, 64)),
        (25.0, (58, 62, 65, 69)),
        (37.0, (53, 57, 60, 64, 67)),
        (49.0, (48, 53, 55, 60)),
    ]
    for i, (start, notes) in enumerate(chords):
        for j, m in enumerate(notes):
            s = note(midi(m), 4.2, decay=2.2 + 0.15 * j, seed=i * 10 + j)
            add(s, start + 0.02 * j, pan=-0.35 + 0.18 * j, gain=0.052)

    # --- upright bass under each chord ----------------------------------
    for i, (start, notes) in enumerate(chords):
        root = midi(notes[0] - 12)
        s = note(root, 3.0, amps=((1, 1.0), (2, 0.20), (3, 0.05)),
                 decay=1.5, attack=0.02, seed=100 + i)
        add(s, start + 0.04, pan=0.0, gain=0.085)

    # --- bell: she crosses the room -------------------------------------
    for k, (f, g) in enumerate(((880.0, 1.0), (1318.5, 0.45))):
        s = note(f, 3.0, amps=((1, 1.0), (2, 0.10), (3, 0.04)),
                 decay=1.1, attack=0.004, seed=200 + k)
        add(s, cross + 0.05 * k, pan=0.15, gain=0.030 * g)

    # --- brushed pulse, only once they are talking -----------------------
    start_brush = cross + 5.0
    for i, bt in enumerate(np.arange(start_brush, dur - 2.0, 0.5)):
        r = np.random.default_rng(300 + i)
        n = int(0.09 * SR)
        tt = np.arange(n) / SR
        burst = r.normal(0, 1, n) * np.exp(-tt / 0.022)
        # soften the top end, keep it brushed rather than hissy
        burst = np.convolve(burst, np.ones(6) / 6, mode="same")
        env = env_at(tt + bt, [(start_brush, 0.0), (start_brush + 3, 1.0), (dur - 4, 1.0), (dur, 0.0)])
        add(burst * env, bt, pan=(-0.25 if i % 2 else 0.25), gain=0.016)

    # --- tail: thin out to the chord decay ------------------------------
    fade = env_at(t, [(0, 1), (dur - 2.6, 1), (dur - 0.6, 0.25), (dur, 0.0)])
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
    print(f"wrote {a.out}  dur {dur:.2f}s  cross {cross:.2f}s  peak {20*np.log10(peak):.1f} dBFS")


if __name__ == "__main__":
    main()
