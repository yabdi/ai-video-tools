#!/usr/bin/env python3
"""Synthesize a continuous diner room bed for "Most Mornings".

Every Wan take carries its own room tone, and they do not match shot to shot — the
cuts then "breathe" as the background changes. This bed is mixed under the whole
scene at a fixed, very low level, outside the score and outside the ducking, so the
background is continuous across every cut.

Layers: 60 Hz mains hum (+ harmonics), HVAC band noise 80–800 Hz, and a thin high air
band. No clatter, no voices, nothing that could read as an event.

Usage: make_room.py --dur 60.0 --out room_tone.wav
Output: 48 kHz 16-bit stereo WAV, peak about -30 dBFS.
"""
import argparse
import wave

import numpy as np

SR = 48000


def band_noise(n, lo, hi, seed):
    r = np.random.default_rng(seed)
    x = r.normal(0, 1, n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    mask = 1.0 / (1.0 + (f / hi) ** 4)
    mask *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-9)) ** 4)
    y = np.fft.irfft(X * mask, n)
    return y / (np.abs(y).max() or 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="room_tone.wav")
    ap.add_argument("--dur", type=float, default=60.0)
    a = ap.parse_args()

    n = int(a.dur * SR)
    t = np.arange(n) / SR

    # mains hum: 60 Hz and its harmonics, with a slow wobble
    hum = np.zeros(n)
    for k, w in ((1, 1.0), (2, 0.45), (3, 0.22), (5, 0.08)):
        hum += w * np.sin(2 * np.pi * 60.0 * k * t + 0.7 * k)
    hum *= 1.0 + 0.06 * np.sin(2 * np.pi * 0.07 * t)

    # HVAC: low band noise, slowly breathing
    hvac_l = band_noise(n, 80, 800, 11) * (1.0 + 0.10 * np.sin(2 * np.pi * 0.05 * t + 1.1))
    hvac_r = band_noise(n, 80, 800, 12) * (1.0 + 0.10 * np.sin(2 * np.pi * 0.05 * t + 2.3))

    # thin high air
    air_l = band_noise(n, 2000, 9000, 13)
    air_r = band_noise(n, 2000, 9000, 14)

    L = hum * 0.30 + hvac_l * 0.55 + air_l * 0.10
    R = hum * 0.30 + hvac_r * 0.55 + air_r * 0.10

    peak = max(np.abs(L).max(), np.abs(R).max()) or 1.0
    # about -30 dBFS: audible only as glue, never as a sound
    L = L / peak * 0.0316
    R = R / peak * 0.0316

    stereo = np.empty((n, 2), dtype=np.int16)
    stereo[:, 0] = np.clip(L, -1, 1) * 32767
    stereo[:, 1] = np.clip(R, -1, 1) * 32767
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())
    print("wrote %s  %.2fs  peak -30.0 dBFS" % (a.out, a.dur))


if __name__ == "__main__":
    main()
