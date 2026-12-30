"""Dot-matrix onsen hero with a light (safe) steam veil.

Builds the 96x96 dot portrait from the raw onsen plate, then screens a
clipped copy of the same fog used on `assets/yamato-onsen.jpg` (water, wisp,
central veil) inside the rounded frame — thin enough that the dot figure
still reads, thick enough that the plate matches the fogged photo.
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import make_dot_art as dot          # noqa: E402
import make_onsen_fog as fog        # noqa: E402

W = H = 1024
RAW = os.path.join(HERE, "source", "yamato-onsen-raw.jpg")
OUT = os.path.join(ROOT, "assets", "yamato-dot.png")

FRAME = (64, 64, 960, 960)
RADIUS = 46

# strength knobs — keep these a touch below the photo's heavy pass
FOG_K = 0.9
VEIL = 125
GRID = 96
GAMMA = 1.5


def build(out_path=OUT, k=FOG_K, veil=VEIL):
    tmp = os.path.join(os.path.dirname(out_path), "_dot_base.png")
    dot.build(RAW, tmp, grid=GRID, gamma=GAMMA)
    base = Image.open(tmp).convert("RGB")
    os.remove(tmp)

    water = fog.fog_layer(7, 30, (-160, 500, W + 160, 1150), 44, 172)
    wisp = fog.fog_layer(11, 26, (-200, 70, W + 200, 1050), 62, 122)
    water = ImageChops.multiply(water, fog.vertical_ramp(0, H, 1.25))
    wisp = ImageChops.multiply(wisp, fog.vertical_ramp(0, H, 0.8))
    mist = ImageChops.add(water, wisp)

    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse([-80, 130, W + 80, H + 60], fill=veil)
    v = v.filter(ImageFilter.GaussianBlur(90))
    mist = ImageChops.add(mist, v)
    mist = mist.point(lambda x: int(min(255, x * k)))

    steam = Image.new("RGB", (W, H), (236, 243, 250))
    fog_rgb = Image.composite(steam, Image.new("RGB", (W, H), (0, 0, 0)), mist)
    fogged = ImageChops.screen(base, fog_rgb)

    # clip the fog to the rounded frame so the navy margin stays clean
    mask = dot.rounded_mask(W, FRAME, RADIUS)
    out = Image.composite(fogged, base, mask)

    # restore the frame border + orbit rings on top of the fog
    d = ImageDraw.Draw(out)
    d.rounded_rectangle([FRAME[0], FRAME[1], FRAME[2] - 1, FRAME[3] - 1],
                        radius=RADIUS, outline=(38, 54, 86), width=2)

    out.save(out_path, "PNG", optimize=True)
    print("saved", out_path, os.path.getsize(out_path))


if __name__ == "__main__":
    build()
