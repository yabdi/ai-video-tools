#!/usr/bin/env python3
"""Build the WhatsApp delivery cut of an episode.

    aiv-whatsapp --cut en
    aiv-whatsapp --cut cn

WhatsApp does not read a video's embedded cover art — the preview it shows in the chat
is the **first frame**. The episode master opens on a black title card, so sharing that
file gives a black preview. This builder replaces the card with the episode's own
thumbnail plus the title, so the preview *is* the poster, then sizes the file just under
WhatsApp's ~16 MB media limit so its own re-encode does less damage. Cover art is still
attached (stream 2) for players and file managers that do read it.

Output: whatsapp/most-mornings-episode-<n>-<cut>-whatsapp.mp4  (n from build.conf)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFont
# build.conf lives in the project folder (the prelude cd's there); aivconf is in lib/
sys.path.insert(0, os.path.join(os.environ.get("AIV_REPO", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")), "lib"))
from aivconf import conf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720
CARD_SECONDS = 3
VIDEO_KBPS = 660
AUDIO_KBPS = 96
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def series_upper():
    """The series name on the card — build.conf `series=`, through the shared reader."""
    return (conf("series") or "TITLE").upper()


def run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args], check=True)


def card(thumb: str, out: str) -> None:
    """The poster: thumbnail, smooth shadow from the middle, serif title."""
    im = Image.open(thumb).convert("RGB").resize((W, H))
    im = ImageEnhance.Brightness(im).enhance(0.92)
    im = ImageEnhance.Contrast(im).enhance(1.06)

    alpha = Image.new("L", (1, H), 0)
    for y in range(H):
        t = 0.0 if y < 360 else (y - 360) / (H - 360)
        alpha.putpixel((0, y), int(255 * (t ** 1.5) * 0.88))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    im = Image.composite(black, im, alpha.resize((W, H)))

    f1 = ImageFont.truetype(SERIF_B, 62)
    f2 = ImageFont.truetype(SERIF, 27)
    draw = ImageDraw.Draw(im)
    ep = conf("episode")
    t1, t2 = series_upper(), f"E P I S O D E  {ep}"
    w1 = draw.textbbox((0, 0), t1, font=f1)[2]
    w2 = draw.textbbox((0, 0), t2, font=f2)[2]
    draw.text(((W - w1) // 2, 516), t1, font=f1, fill=(255, 255, 255))
    draw.rectangle([(W - 160) // 2, 612, (W + 160) // 2, 613], fill=(255, 255, 255, 150))
    draw.text(((W - w2) // 2, 634), t2, font=f2, fill=(245, 245, 245))

    png = out + ".png"
    im.save(png)
    run("-loop", "1", "-i", png, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", str(CARD_SECONDS),
        "-vf", "scale=1280:720,format=yuv420p,fade=t=in:st=0:d=0.4", "-r", "30",
        "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", out)
    os.remove(png)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", default="en", choices=["en", "cn"])
    ap.add_argument("--kbps", type=int, default=VIDEO_KBPS)
    ap.add_argument("--width", type=int, default=1280)
    a = ap.parse_args()

    cut = a.cut
    master = f"final-{cut}.mp4" if cut == "cn" else "final.mp4"
    thumb = f"thumbs/thumb-ep3-{cut}.jpg"
    for f in (master, thumb):
        if not os.path.exists(os.path.join(HERE, f)):
            sys.exit(f"missing {f}")

    out_dir = os.path.join(HERE, "whatsapp")
    os.makedirs(out_dir, exist_ok=True)
    card_mp4 = os.path.join(out_dir, "card.mp4")
    src = os.path.join(out_dir, "source.mp4")
    enc = os.path.join(out_dir, "encoded.mp4")
    dst = os.path.join(out_dir, f"most-mornings-episode-{conf('episode')}-{cut}-whatsapp.mp4")
    log = "/tmp/whatsapp-2pass"

    os.chdir(HERE)
    card(thumb, card_mp4)

    with open(os.path.join(out_dir, "list.txt"), "w") as f:
        f.write("file 'card.mp4'\nfile '../%s'\n" % master)
    run("-f", "concat", "-safe", "0", "-i", os.path.join(out_dir, "list.txt"),
        "-c", "copy", src)

    # two passes so the file lands just under the 16 MB media limit, not wherever CRF puts it
    vf = f"scale={a.width}:-2" if a.width != 1280 else "scale=1280:720"
    run("-i", src, "-vf", vf, "-c:v", "libx264", "-b:v", f"{a.kbps}k", "-preset", "slow",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-pass", "1", "-passlogfile", log, "-an", "-f", "mp4", "/dev/null")
    run("-i", src, "-vf", vf, "-c:v", "libx264", "-b:v", f"{a.kbps}k", "-preset", "slow",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-pass", "2", "-passlogfile", log,
        "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", enc)

    run("-i", enc, "-i", thumb, "-map", "0", "-map", "1", "-c", "copy",
        "-disposition:v:1", "attached_pic", dst)

    for tmp in (src, enc, card_mp4):
        os.remove(tmp)
    mb = os.path.getsize(dst) / 1e6
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", dst], capture_output=True, text=True).stdout.strip()
    print(f"{dst}\n  {mb:.2f} MB, {float(dur):.2f} s, cover art attached"
          + ("  ⚠ over 16 MB — lower --kbps" if mb > 16 else ""))


if __name__ == "__main__":
    main()
