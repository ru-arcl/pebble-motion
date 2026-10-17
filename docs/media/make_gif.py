"""Regenerate docs/media/demo.gif from real snapshots of the browser demo.

    python docs/media/make_gif.py [--chrome /usr/bin/google-chrome]

Each frame is a headless-Chrome screenshot of docs/index.html at a fractional plan time
(``?map=...&mode=...&t=...&ui=stage``), so the GIF shows exactly what the demo renders.
Needs Google Chrome or Chromium and Pillow.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.abspath(os.path.join(HERE, "..", "index.html"))
OUT = os.path.join(HERE, "demo.gif")
W, H = 960, 600

# (map, mode, number of moves in the preset plan, time step per frame)
SCENES = [("fifteen", "pmr", 7, 0.2), ("rooms", "pmr", 55, 0.5), ("bracelet", "pmr", 8, 0.25)]


def shoot(chrome, url, path, attempts=4):
    """One headless screenshot; ``--screenshot`` occasionally hangs, so retry with a fresh profile."""
    for k in range(attempts):
        with tempfile.TemporaryDirectory() as profile:
            try:
                subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                                "--no-default-browser-check", f"--user-data-dir={profile}",
                                f"--window-size={W},{H}", f"--screenshot={path}", url],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
                return
            except subprocess.TimeoutExpired:
                if k == attempts - 1:
                    raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", default=shutil.which("google-chrome") or shutil.which("chromium") or "chromium")
    args = ap.parse_args()
    frames, durations = [], []
    with tempfile.TemporaryDirectory() as tmp:
        k = 0
        for name, mode, moves, dt in SCENES:
            steps = int(round(moves / dt))
            for i in range(steps + 1):
                t = min(moves, i * dt)
                path = os.path.join(tmp, f"{k:04d}.png")
                shoot(args.chrome, f"file://{PAGE}?map={name}&mode={mode}&t={t:.3f}&ui=stage&theme=light", path)
                frames.append(Image.open(path).convert("RGB"))
                durations.append(1600 if i in (0, steps) else 70)
                k += 1
    # crop every frame to the union of the content (the page background is uniform)
    from PIL import ImageChops
    bg = Image.new("RGB", frames[0].size, frames[0].getpixel((W - 2, H - 2)))
    box = None
    for f in frames:
        b = ImageChops.difference(f, bg).getbbox()
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (max(0, box[0] - 8), max(0, box[1] - 8), min(W, box[2] + 8), min(H, box[3] + 8))
    frames = [f.crop(box) for f in frames]
    pal = frames[0].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(OUT, save_all=True, append_images=gif[1:], duration=durations, loop=0, optimize=True)
    print(f"wrote {os.path.relpath(OUT)}: {len(gif)} frames, {os.path.getsize(OUT) // 1024} KiB")


if __name__ == "__main__":
    main()
