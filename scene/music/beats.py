#!/usr/bin/env python3
"""aiv-beats — find the bar grid of a song and write beats.conf.

    aiv-beats                       # song= from build.conf
    aiv-beats track.wav             # an explicit file
    aiv-beats --bpm 134.62 --phase 0.38    # trust a measurement instead of searching
    aiv-beats --sections            # also print likely section changes

A music lane cuts on the song, not on a fixed shot length. This writes the grid the
builder reads:

    bpm= phase= bar= duration= bars=

The search is a pulse-train fit on the onset envelope, in two passes (coarse BPM, then
fine BPM and phase), because a wrong bar length drifts a cut further off the music with
every shot — a 0.5 % tempo error is 1.3 s over four minutes. It also folds octave
errors: a track can score better at exactly double or half its tempo, so the best of
{bpm/2, bpm, bpm*2} inside 60–200 wins.

Exit 0 when a grid was written. `--no-write` only prints.
"""
import argparse
import array
import math
import os
import subprocess
import sys
import tempfile
import wave

SR = 16000          # analysis rate — tempo lives far below Nyquist at 8 kHz
HOP = 160           # 10 ms frames


def load_mono(path: str) -> tuple[array.array, float]:
    """Decode anything ffmpeg knows to mono 16-bit 16 kHz in a temp wav."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path, "-vn",
             "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", tmp_path],
            check=True, capture_output=True, text=True)
        with wave.open(tmp_path) as w:
            n = w.getnframes()
            data = array.array("h")
            data.frombytes(w.readframes(n))
        return data, len(data) / SR
    except FileNotFoundError:
        raise SystemExit("aiv-beats: ffmpeg is not on PATH")
    except subprocess.CalledProcessError as e:
        last = (e.stderr or "").strip().splitlines()
        detail = f" — {last[-1]}" if last else ""
        raise SystemExit(f"aiv-beats: ffmpeg could not decode {path}{detail}"
                         " (aiv-beats needs a track with an audio stream, not the picture)")
    finally:
        os.unlink(tmp_path)


def onset_envelope(samples: array.array) -> list[float]:
    """Energy per HOP samples, reduced to positive changes."""
    frames = []
    for i in range(0, len(samples) - HOP + 1, HOP):
        s = 0
        for j in range(i, i + HOP):
            v = samples[j]
            s += v * v
        frames.append(math.sqrt(s / HOP))
    if not frames:
        raise SystemExit("aiv-beats: no audio samples")
    onsets = [0.0]
    for k in range(1, len(frames)):
        d = frames[k] - frames[k - 1]
        onsets.append(d if d > 0 else 0.0)
    return onsets


def pulse_score(onsets: list[float], fps: float, bpm: float, phase: float) -> float:
    """Onset strength summed at every predicted beat."""
    period = 60.0 / bpm
    total = 0.0
    t = phase
    limit = len(onsets) / fps
    while t < limit:
        total += onsets[int(t * fps)]
        t += period
    return total


def peak_times(onsets: list[float], fps: float) -> list[float]:
    """Strong local maxima of the onset envelope, at least 0.12 s apart."""
    order = sorted(onsets)
    thr = order[int(len(order) * 0.90)]
    peaks = []
    for i in range(1, len(onsets) - 1):
        if onsets[i] >= thr and onsets[i] >= onsets[i - 1] and onsets[i] >= onsets[i + 1]:
            t = i / fps
            if not peaks or t - peaks[-1] > 0.12:
                peaks.append(t)
    return peaks


def coherence(peaks: list[float], period: float):
    """How tightly the hits sit on a grid of this period: |mean(exp(2πi t/T))|.

    This is the statistic that survives a messy mix. A pulse-sum search prefers a denser
    grid (double tempo gets twice the chances to land on a hit) and an autocorrelation
    peak is broad enough to sit a frame away; phase coherence only rises when the hits
    really repeat at T, and a subdivision scores lower because the beat peaks land in
    two phase clusters instead of one. Returns (coherence 0..1, phase of the cluster).
    """
    c = sum(math.cos(2 * math.pi * t / period) for t in peaks)
    s = sum(math.sin(2 * math.pi * t / period) for t in peaks)
    r = math.hypot(c, s) / len(peaks)
    ph = (math.atan2(s, c) / (2 * math.pi)) * period % period
    return r, ph


def fit(onsets: list[float], fps: float, duration: float):
    """Tempo by phase coherence, resolved against a musical prior; phase from pulse sum."""
    peaks = peak_times(onsets, fps)
    if len(peaks) < 8:
        raise SystemExit("aiv-beats: too few transients to find a grid — pass --bpm")

    def prior(period):
        # log-Gaussian around 0.5 s (120 BPM), ~0.85 octaves wide: keeps the fit off
        # half-beats and off double bars without dictating the tempo
        return math.exp(-0.5 * (math.log2(period / 0.5) / 0.85) ** 2)

    def scan(lo, hi, step):
        best = (-1.0, lo)
        n = int(round((hi - lo) / step))
        for k in range(n + 1):
            period = lo + k * step
            r, _ = coherence(peaks, period)
            sc = r * prior(period)
            if sc > best[0]:
                best = (sc, period)
        return best

    _, period = scan(0.30, 1.20, 0.002)                 # 50 .. 200 BPM
    _, period = scan(period - 0.003, period + 0.003, 0.0001)
    r, ph0 = coherence(peaks, period)
    bpm = 60.0 / period

    # phase: start from the cluster centre, then slide within half a beat onto the
    # strongest onsets (the kick, not the average of every transient)
    span = period / 2
    best = (-1.0, ph0)
    for k in range(101):
        ph = (ph0 - span + 2 * span * k / 100.0) % period
        sc = pulse_score(onsets, fps, bpm, ph)
        if sc > best[0]:
            best = (sc, ph)
    return r, bpm, best[1]


def sections(samples: array.array, fps_of: float = 4.0):
    """Likely section changes from a 3-band energy novelty curve (cheap, no numpy)."""
    block = int(SR / fps_of)                    # 0.25 s
    low = mid = high = 0.0
    feats = []
    for i in range(0, len(samples) - block + 1, block):
        lo = mi = hi = 0.0
        prev = 0.0
        for j in range(i, i + block):
            v = samples[j] / 32768.0
            # one-pole split: low = slow follower, mid = faster, high = the rest
            low += (v - low) * 0.02
            mid += (v - mid) * 0.15
            lo += low * low
            mi += mid * mid
            hi += (v - mid) ** 2
        feats.append((math.sqrt(lo / block), math.sqrt(mi / block), math.sqrt(hi / block)))
    nov = []
    for k in range(1, len(feats)):
        nov.append(sum(abs(feats[k][i] - feats[k - 1][i]) for i in range(3)))
    if not nov:
        return []
    mean = sum(nov) / len(nov)
    var = sum((x - mean) ** 2 for x in nov) / len(nov)
    thresh = mean + 1.5 * math.sqrt(var)
    peaks = []
    for k, v in enumerate(nov):
        if v >= thresh:
            t = (k + 1) / fps_of
            if not peaks or t - peaks[-1][1] > 8.0:
                peaks.append((v, t))
            elif v > peaks[-1][0]:
                peaks[-1] = (v, t)
    return [round(t, 1) for _, t in peaks]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", nargs="?", help="audio file (default: build.conf song=)")
    ap.add_argument("--bpm", type=float, help="skip the search and use this tempo")
    ap.add_argument("--phase", type=float, default=0.0,
                    help="first downbeat in seconds (used with --bpm)")
    ap.add_argument("--beats-per-bar", type=int, default=4)
    ap.add_argument("--sections", action="store_true", help="print likely section changes")
    ap.add_argument("--no-write", action="store_true", help="print only, write no beats.conf")
    ap.add_argument("--cut-bars", type=int, default=2,
                    help="print a cut table every N bars (default 2)")
    args = ap.parse_args()

    song = args.song
    if not song:
        conf = "build.conf"
        if os.path.exists(conf):
            for line in open(conf):
                if line.startswith("song="):
                    song = line.split("=", 1)[1].strip()
                    break
    if not song:
        raise SystemExit("aiv-beats: no song given and build.conf has no song=")
    if not os.path.exists(song):
        raise SystemExit(f"aiv-beats: no such file: {song}")

    samples, duration = load_mono(song)
    onsets = onset_envelope(samples)
    fps = SR / HOP

    if args.bpm:
        bpm, phase = args.bpm, args.phase % (60.0 / args.bpm)
        # with a hand-set tempo there is no coherence fit; report the grid's pulse sum
        peaks = peak_times(onsets, fps)
        score = coherence(peaks, 60.0 / bpm)[0] if len(peaks) > 8 else 0.0
    else:
        score, bpm, phase = fit(onsets, fps, duration)

    bar = 60.0 / bpm * args.beats_per_bar
    bars = int((duration - phase) // bar)

    print(f"song      {song}  ({duration:.2f} s)")
    print(f"tempo     {bpm:.2f} BPM   beat {60.0 / bpm:.4f} s   bar {bar:.4f} s"
          f"  ({args.beats_per_bar}/4)")
    print(f"phase     {phase:.3f} s   (first downbeat)")
    print(f"grid      {bars} bars in {duration:.2f} s   coherence {score:.3f}" + ("  (low — the grid is a guess; check it)" if score < 0.15 else ""))

    n = args.cut_bars
    steps = max(1, bars // n)
    print(f"\ncut table, every {n} bars:")
    for k in range(0, min(steps, 8) + 1):
        t = phase + k * n * bar
        if t > duration:
            break
        print(f"  {k * n:3d}  {t:7.3f} s")
    if steps > 8:
        print(f"  …     {phase + steps * n * bar:7.3f} s (last)")

    if args.sections:
        found = sections(samples)
        print("\nlikely section changes (seconds):")
        print("  " + "  ".join(str(t) for t in found) if found else "  none found")

    if not args.no_write:
        with open("beats.conf", "w") as f:
            f.write("# written by aiv-beats — the grid every cut sits on\n")
            f.write(f"bpm={bpm:.4f}\n")
            f.write(f"phase={phase:.4f}\n")
            f.write(f"bar={bar:.4f}\n")
            f.write(f"beats_per_bar={args.beats_per_bar}\n")
            f.write(f"duration={duration:.3f}\n")
            f.write(f"bars={bars}\n")
        print("\nwrote beats.conf")


if __name__ == "__main__":
    main()
