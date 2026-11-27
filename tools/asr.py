#!/usr/bin/env python3
"""asr - transcribe audio/video with faster-whisper on the local GPU.

Why this exists: a bare transcript is not evidence. Speech recognition over
rain, traffic or a score will happily invent a sentence that fits the prompt,
and it reads exactly like a real one. So every segment is printed with the
numbers that expose that:

  lp  avg_logprob        <- low (more negative) = the model was unsure
  ns  no_speech_prob     <- high = "there may be no speech here at all"
  cr  compression_ratio  <- high = repetitive/looped decode (classic hallucination)

A segment is flagged when any of those look wrong. Treat flagged text as
unproven, and confirm a real spoken word with a spectrogram, not this output.

Examples
  asr probe.mp4
  asr probe.mp4 --json auto            # also write probe.asr.json
  asr take.mp4 --model large-v3 --srt auto --words
  asr take.mp4 --device cpu            # compare against the GPU run
"""
import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

DEFAULT_MODEL = "large-v3"

# Segment suspicion thresholds (see module docstring).
LP_BAD = -0.80
NS_BAD = 0.50
CR_BAD = 2.40
WPS_BAD = 5.5   # words per second. Deliberately loose: a furious shout really
                # does hit ~4-5 wps, so this only catches rates no human reaches.
                # Treat it as a hint; "sparse" and "past-eof" are the strong tells.


def _reread_with_cuda_libs():
    """faster-whisper (CTranslate2) dlopen()s libcudnn.so.9 / libcublas.so.12 by
    bare soname. The nvidia-*-cu12 wheels drop them in site-packages/nvidia/*/lib,
    which is not on the loader path, so put it there and re-exec once.

    NB: resolve site-packages via sysconfig, NOT Path(sys.executable).resolve() —
    a venv's bin/python3 is a symlink to /usr/bin/python3, so resolving it lands
    in /usr/lib and silently finds nothing.
    """
    if os.environ.get("_ASR_LD_READY"):
        return
    import sysconfig
    dirs = []
    for key in ("purelib", "platlib"):
        base = sysconfig.get_paths().get(key)
        if base:
            dirs += glob.glob(os.path.join(base, "nvidia", "*", "lib"))
    dirs = sorted({d for d in dirs if os.path.isdir(d)})
    if not dirs:
        return
    os.environ["_ASR_LD_READY"] = "1"
    os.environ["LD_LIBRARY_PATH"] = ":".join(dirs + [os.environ.get("LD_LIBRARY_PATH", "")]).strip(":")
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])


def ts(seconds, sep=","):
    """HH:MM:SS,mmm for SRT / HH:MM:SS.mmm for VTT."""
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def flags_for(seg, media_duration=None):
    """Return (list_of_flags, is_suspicious)."""
    out = []
    if seg.avg_logprob is not None and seg.avg_logprob < LP_BAD:
        out.append(f"lp={seg.avg_logprob:.2f}")
    if seg.no_speech_prob is not None and seg.no_speech_prob > NS_BAD:
        out.append(f"ns={seg.no_speech_prob:.2f}")
    if seg.compression_ratio is not None and seg.compression_ratio > CR_BAD:
        out.append(f"cr={seg.compression_ratio:.2f}")
    # speaking-rate sanity, in both directions:
    #  - too fast (11 words in 1.6 s) = fitting the prompt to a noise burst
    #  - too slow on a long span (2 words stretched over 21 s) = a decode
    #    spread across silence it could not actually hear
    span = seg.end - seg.start
    nwords = len(seg.text.split())
    if span > 0.4 and nwords / span > WPS_BAD:
        out.append(f"wps={nwords / span:.1f}")
    elif span >= 6.0 and nwords / span < 1.0:
        out.append(f"sparse={nwords / span:.1f}wps")
    if media_duration and seg.end > media_duration + 0.5:
        out.append("past-eof")
    return out, bool(out)


def srt_text(segments):
    blocks = []
    for i, s in enumerate(segments, 1):
        blocks.append(f"{i}\n{ts(s.start)} --> {ts(s.end)}\n{s.text.strip()}\n")
    return "\n".join(blocks)


def vtt_text(segments):
    blocks = ["WEBVTT\n"]
    for i, s in enumerate(segments, 1):
        blocks.append(f"{i}\n{ts(s.start, '.')} --> {ts(s.end, '.')}\n{s.text.strip()}\n")
    return "\n".join(blocks)


def emit_json(path, media, args, meta, segments):
    payload = {
        "file": str(media),
        "model": args.model,
        "device": meta["device"],
        "compute_type": meta["compute_type"],
        "language": meta["language"],
        "language_probability": meta["language_probability"],
        "duration": meta["duration"],
        "elapsed_seconds": round(meta["elapsed"], 3),
        "realtime_factor": round(meta["rtf"], 3),
        "suspicious_segments": sum(1 for s in segments if flags_for(s, meta["duration"])[1]),
        "segments": [
            {
                "start": round(s.start, 3),
                "end": round(s.end, 3),
                "text": s.text.strip(),
                "avg_logprob": None if s.avg_logprob is None else round(s.avg_logprob, 4),
                "no_speech_prob": None if s.no_speech_prob is None else round(s.no_speech_prob, 4),
                "compression_ratio": None if s.compression_ratio is None else round(s.compression_ratio, 4),
                "flagged": flags_for(s, meta["duration"])[1],
                "words": [
                    {"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word, "probability": round(w.probability, 3)}
                    for w in (s.words or [])
                ],
            }
            for s in segments
        ],
    }
    out = Path(path if path not in (None, "auto") else Path(media).with_suffix(".asr.json"))
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out


def load_audio(path):
    """Decode to 16 kHz mono float32 with ffmpeg.

    Deliberately does NOT use faster_whisper.audio.decode_audio: that calls
    av.open(metadata_errors=...), an API PyAV 16+ removed, so a routine
    `pip install -U av` breaks transcription with a TypeError. ffmpeg is
    installed and its CLI is stable.
    """
    import subprocess
    import numpy as np

    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le",
           "-ac", "1", "-ar", "16000", "-acodec", "pcm_f32le", "-"]
    try:
        raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    except FileNotFoundError:
        from faster_whisper.audio import decode_audio
        return decode_audio(str(path), sampling_rate=16000)
    return np.frombuffer(raw, dtype=np.float32).copy()


def transcribe_one(model, args, media, device, compute):
    t0 = time.time()
    audio = load_audio(media)
    segments, info = model.transcribe(
        audio,
        language=args.language,
        beam_size=args.beam_size,
        vad_filter=not args.no_vad,
        word_timestamps=args.words,
        condition_on_previous_text=False if args.no_context else True,
    )
    segments = list(segments)  # generator -> concrete list
    elapsed = time.time() - t0
    dur = info.duration or 0.0
    meta = {
        "device": device,
        "compute_type": compute,
        "language": info.language,
        "language_probability": round(info.language_probability, 4) if info.language_probability else None,
        "duration": round(dur, 3),
        "elapsed": elapsed,
        "rtf": (elapsed / dur) if dur else 0.0,
    }
    return segments, meta


def main():
    ap = argparse.ArgumentParser(description="Transcribe media with faster-whisper (GPU by default).")
    ap.add_argument("files", nargs="+", help="audio or video files")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=f"whisper model (default {DEFAULT_MODEL}; also turbo, medium, small, base)")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--compute-type", default=None, help="override (default: float16 on cuda, int8 on cpu)")
    ap.add_argument("--language", default=None, help="ISO code, e.g. en (default: auto-detect)")
    ap.add_argument("--beam-size", type=int, default=5)
    ap.add_argument("--words", action="store_true", help="word-level timestamps")
    ap.add_argument("--no-vad", action="store_true", help="disable silero VAD (default: on)")
    ap.add_argument("--no-context", action="store_true", help="do not condition on previous text (less looping)")
    ap.add_argument("--json", nargs="?", const="auto", default=None, metavar="PATH",
                    help="write JSON with confidences; bare flag writes <file>.asr.json")
    ap.add_argument("--srt", nargs="?", const="auto", default=None, metavar="PATH")
    ap.add_argument("--vtt", nargs="?", const="auto", default=None, metavar="PATH")
    ap.add_argument("-q", "--quiet", action="store_true", help="no per-segment timeline")
    args = ap.parse_args()

    _reread_with_cuda_libs()

    from faster_whisper import WhisperModel

    device = args.device
    if device == "auto":
        device = "cuda"
        try:
            import ctranslate2
            if ctranslate2.get_cuda_device_count() < 1:
                device = "cpu"
        except Exception:
            device = "cpu"
    compute = args.compute_type or ("float16" if device == "cuda" else "int8")

    print(f"loading {args.model} on {device}/{compute} ...", file=sys.stderr)
    used_device, used_compute = device, compute
    try:
        model = WhisperModel(args.model, device=device, compute_type=compute)
    except Exception as exc:
        if device == "cuda":
            print(f"!! cuda load failed ({type(exc).__name__}: {exc}); falling back to cpu/int8", file=sys.stderr)
            used_device, used_compute = "cpu", "int8"
            model = WhisperModel(args.model, device="cpu", compute_type="int8")
        else:
            raise

    rc = 0
    for media in args.files:
        p = Path(media)
        if not p.exists():
            print(f"!! no such file: {p}", file=sys.stderr)
            rc = 2
            continue
        segments, meta = transcribe_one(model, args, p, used_device, used_compute)
        if not args.quiet:
            lp_note = "words" if args.words else ""
            print(f"\n== {p.name}  {meta['duration']:.2f}s  "
                  f"[{meta['device']}/{meta['compute_type']}]  "
                  f"lang={meta['language']}({meta['language_probability']})  "
                  f"{meta['elapsed']:.2f}s  rtf={meta['rtf']:.2f}x {lp_note}")
            if not segments:
                print("   (no speech detected)")
            for s in segments:
                fl, bad = flags_for(s, meta["duration"])
                tag = "SUSPECT" if bad else "ok     "
                print(f"  [{ts(s.start, '.')[3:]} -> {ts(s.end, '.')[3:]}] "
                      f"lp={s.avg_logprob:+.2f} ns={s.no_speech_prob:.2f} "
                      f"cr={s.compression_ratio:.2f} {tag} {s.text.strip()}")
                if bad:
                    print(f"      ^ {' '.join(fl)} - do not trust without a spectrogram check")
        if args.json is not None:
            print(f"  json -> {emit_json(args.json, p, args, meta, segments)}", file=sys.stderr)
        if args.srt is not None:
            out = Path(args.srt if args.srt != "auto" else p.with_suffix(".srt"))
            out.write_text(srt_text(segments), encoding="utf-8")
            print(f"  srt  -> {out}", file=sys.stderr)
        if args.vtt is not None:
            out = Path(args.vtt if args.vtt != "auto" else p.with_suffix(".vtt"))
            out.write_text(vtt_text(segments), encoding="utf-8")
            print(f"  vtt  -> {out}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
