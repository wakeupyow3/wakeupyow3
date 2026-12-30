"""Steam/fog pass for the Yamato onsen plate.

Slight gaussian blur + layered drifting mist: dense warm-white at the water
line, wispy veils over the figure and edges, cool blue haze in the sky.
Deterministic (fixed seed), so re-running reproduces the same plate.
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "yamato-onsen.jpg")

W = H = 1024


def fog_layer(seed, count, bounds, blur, max_alpha):
    """Soft blobs drawn on an L mask, blurred hard -> cloud shapes."""
    rnd = random.Random(seed)
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    x0, y0, x1, y1 = bounds
    for _ in range(count):
        cx = rnd.uniform(x0, x1)
        cy = rnd.uniform(y0, y1)
        rx = rnd.uniform(60, 210)
        ry = rnd.uniform(40, 130)
        a = rnd.randint(min(40, max_alpha), max_alpha)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=a)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    return m


def vertical_ramp(top, bottom, softness=1.4, invert=False):
    """Mask L gradient: 0 at one edge to 255 at the other."""
    m = Image.new("L", (W, H), 0)
    px = m.load()
    for y in range(H):
        t = y / (H - 1)
        if invert:
            t = 1.0 - t
        t = max(0.0, min(1.0, (t - 0.5) * softness + 0.5))
        v = int(255 * t)
        for x in range(W):
            px[x, y] = v
    return m


def build(src_path, out_path=OUT, blur=1.25, heavy=False):
    src = Image.open(src_path).convert("RGB")
    if src.size != (W, H):
        src = src.resize((W, H), Image.LANCZOS)

    # 1. base blur ? heavy mode blurs harder so the silhouette stays soft
    base = src.filter(ImageFilter.GaussianBlur(3.0 if heavy else blur))

    # 2. mist masks
    if heavy:
        water = fog_layer(7, 34, (-160, 460, W + 160, 1150), 48, 215)
        wisp = fog_layer(11, 30, (-200, 40, W + 200, 1050), 66, 175)
        sky = fog_layer(23, 12, (200, -100, W + 150, 520), 66, 110)
    else:
        water = fog_layer(7, 22, (-120, 760, W + 120, 1150), 38, 150)
        wisp = fog_layer(11, 14, (-150, 300, W + 150, 900), 56, 85)
        sky = fog_layer(23, 8, (350, -80, W + 150, 420), 62, 60)

    # 3. vertical bias: dense at the water line / bottom, lighter at the face
    ramp_bottom = vertical_ramp(0, H, 1.25)
    ramp_top = vertical_ramp(0, H, 1.25, invert=True)

    water = ImageChops.multiply(water, ramp_bottom)
    sky = ImageChops.multiply(sky, ramp_top)

    # combine masks additively with caps
    mist = ImageChops.add(water, ImageChops.multiply(wisp, vertical_ramp(0, H, 0.8)))
    sky = sky.point(lambda v: int(v * (0.7 if heavy else 0.45)))
    mist = ImageChops.add(mist, sky)
    if heavy:
        # central frosted veil ? covers the figure with a soft steam sheet
        veil = Image.new("L", (W, H), 0)
        vd = ImageDraw.Draw(veil)
        vd.ellipse([-80, 110, W + 80, H + 60], fill=188)
        veil = veil.filter(ImageFilter.GaussianBlur(90))
        mist = ImageChops.add(mist, veil)

    # 4. warm-white steam colour + slight cool tint near edges
    steam = Image.new("RGB", (W, H), (238, 244, 250))
    cool = Image.new("RGB", (W, H), (196, 216, 236))
    tint = Image.new("L", (W, H), 0)
    # mix steam toward cool using a horizontal vignette so edges feel recessed
    tpx = tint.load()
    for x in range(W):
        t = abs(x / (W - 1) - 0.5) * 2
        v = int(255 * (t ** 2) * 0.55)
        for y in range(H):
            tpx[x, y] = v
    steam = Image.composite(cool, steam, tint)

    # 5. screen blend the fog onto the blurred base
    fog_img = Image.composite(steam, Image.new("RGB", (W, H), (0, 0, 0)), mist)
    screened = ImageChops.screen(base, fog_img)

    # 6. final soft halo at the very bottom (rising steam column)
    halo = Image.new("L", (W, H), 0)
    hp = halo.load()
    for y in range(H):
        t = max(0.0, (y - 760) / (H - 760))
        v = int(62 * (t ** 2.0))
        for x in range(W):
            hp[x, y] = v
    if heavy:
        halo = halo.point(lambda v: int(v * 1.25))
    halo = halo.filter(ImageFilter.GaussianBlur(28))
    halo_rgb = Image.merge("RGB", [halo, halo, halo])
    final = ImageChops.screen(screened, ImageChops.multiply(
        Image.new("RGB", (W, H), (210, 232, 246)), halo_rgb))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    final.save(out_path, "JPEG", quality=90, optimize=True, progressive=True)
    print("saved", out_path, os.path.getsize(out_path))


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else OUT
    heavy = len(sys.argv) > 2 and sys.argv[2] == "heavy"
    build(src, heavy=heavy)
