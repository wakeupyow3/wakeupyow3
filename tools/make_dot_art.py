"""Dot-matrix portrait renderer for the wakeupyow profile README.

Reproduces the style of the 'dot matrix' reference: a grid of small square
dots over a dark navy canvas, cool duotone palette, rounded-square frame and
thin orbit rings.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets")


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def gradient(stops, l):
    l = max(0.0, min(1.0, l))
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if l <= t1:
            t = 0.0 if t1 == t0 else (l - t0) / (t1 - t0)
            return lerp(c0, c1, t)
    return stops[-1][1]


# dot colour ramp from shadow to highlight (matches the reference's
# dark-blue -> steel -> pale grey -> warm white progression)
DOT_STOPS = [
    (0.00, (18, 18, 18)),
    (0.18, (34, 34, 34)),
    (0.40, (78, 78, 78)),
    (0.62, (146, 146, 146)),
    (0.80, (200, 200, 200)),
    (0.92, (232, 232, 232)),
    (1.00, (248, 248, 248)),
]

BG_TOP = (9, 9, 9)
BG_BOTTOM = (14, 14, 14)

W = 1024


def rounded_mask(size, box, radius, ss=4):
    """Anti-aliased rounded-rectangle alpha mask."""
    big = Image.new("L", (size * ss, size * ss), 0)
    d = ImageDraw.Draw(big)
    x0, y0, x1, y1 = [v * ss for v in box]
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius * ss, fill=255)
    return big.resize((size, size), Image.LANCZOS)


def build(src_path, out_path, crop=None, grid=96, frame=(64, 64, 960, 960),
          title=None, gamma=1.85):
    src = Image.open(src_path).convert("RGB")
    if crop:
        src = src.crop(crop)
    sw, sh = src.size
    side = min(sw, sh)
    src = src.crop(((sw - side) // 2, 0, (sw - side) // 2 + side, side))
    small = src.resize((grid, grid), Image.LANCZOS)

    # --- background -------------------------------------------------------
    img = Image.new("RGB", (W, W), BG_TOP)
    px = img.load()
    for y in range(W):
        t = y / (W - 1)
        c = lerp(BG_TOP, BG_BOTTOM, t)
        for x in range(W):
            px[x, y] = c

    bg = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bg)
    # faint technical grid
    step = 64
    for i in range(0, W + 1, step):
        a = 10 if i % (step * 2) == 0 else 6
        bd.line([(i, 0), (i, W)], fill=(120, 120, 120, a), width=1)
        bd.line([(0, i), (W, i)], fill=(120, 120, 120, a), width=1)

    # orbit rings behind the portrait
    cx, cy = 512, 512
    rings = [
        (472, (150, 150, 150, 160), 3, 0.0, 360.0, 0),
        (430, (170, 170, 170, 110), 2, 8.0, 118.0, 0),
        (500, (130, 130, 130, 90), 2, 196.0, 312.0, 0),
        (452, (120, 120, 120, 90), 1, 44.0, 172.0, 0),
        (388, (140, 140, 140, 70), 1, 200.0, 336.0, 0),
    ]
    for rad, col, wd, a0, a1, _ in rings:
        bd.arc([cx - rad, cy - rad, cx + rad, cy + rad], a0, a1,
               fill=col, width=wd)

    # glowing dots for the ring arcs (a few bright beads)
    for ang, rad, col in [(24, 430, (220, 220, 220, 210)),
                          (106, 430, (200, 200, 200, 160)),
                          (206, 500, (210, 210, 210, 190)),
                          (302, 500, (190, 190, 190, 160)),
                          (64, 472, (180, 180, 180, 140))]:
        x = cx + rad * math.cos(math.radians(ang))
        y = cy + rad * math.sin(math.radians(ang))
        bd.ellipse([x - 3, y - 3, x + 3, y + 3], fill=col)

    img = Image.alpha_composite(img.convert("RGBA"), bg).convert("RGB")

    # --- dots -------------------------------------------------------------
    fx0, fy0, fx1, fy1 = frame
    fw, fh = fx1 - fx0, fy1 - fy0
    pitch_x = fw / grid
    pitch_y = fh / grid
    dot_side_x = pitch_x * 0.52
    dot_side_y = pitch_y * 0.52

    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    src_px = small.load()
    lum_map = [[0.0] * grid for _ in range(grid)]
    for gy in range(grid):
        for gx in range(grid):
            r, g, b = src_px[gx, gy]
            lum_map[gy][gx] = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    flat = sorted(v for row in lum_map for v in row)
    lo = flat[int(len(flat) * 0.04)]
    hi = flat[int(len(flat) * 0.97)]
    span = max(1e-6, hi - lo)
    for gy in range(grid):
        for gx in range(grid):
            r, g, b = src_px[gx, gy]
            lum = (lum_map[gy][gx] - lo) / span
            lum = max(0.0, min(1.0, lum))
            # push mids down: reference is mostly dark with selective highlights
            lum = lum ** gamma
            col = gradient(DOT_STOPS, lum)
            m = max(r, g, b)
            if m > 0:
                sat = (m - min(r, g, b)) / m
                if sat > 0.18 and lum > 0.28:
                    k = min(0.22, sat * 0.28)
                    col = lerp(col, (r, g, b), k)
            x0 = fx0 + gx * pitch_x + (pitch_x - dot_side_x) / 2
            y0 = fy0 + gy * pitch_y + (pitch_y - dot_side_y) / 2
            # dark cells still show a faint dot so the grid reads as one sheet
            a = 235 if lum > 0.10 else 150
            ld.rectangle([x0, y0, x0 + dot_side_x, y0 + dot_side_y],
                         fill=col + (a,))

    # soft bloom: blurred copy screened/added under the sharp dots
    blur = layer.filter(ImageFilter.GaussianBlur(radius=3.2))
    base = img.convert("RGBA")
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    glow = ImageChops.add(glow, blur, scale=1.0)
    glow.putalpha(glow.getchannel("A").point(lambda v: int(v * 0.38)))
    base = Image.alpha_composite(base, glow)
    base = Image.alpha_composite(base, layer)

    # clip everything inside the rounded-square frame, then draw the border
    mask = rounded_mask(W, (fx0, fy0, fx1, fy1), 46)
    clipped = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    clipped.paste(base, (0, 0), mask)
    out = Image.alpha_composite(Image.new("RGBA", (W, W), (0, 0, 0, 0)), clipped)
    od = ImageDraw.Draw(out)
    od.rounded_rectangle([fx0, fy0, fx1 - 1, fy1 - 1], radius=46,
                         outline=(38, 54, 86, 255), width=2)

    final = Image.alpha_composite(
        Image.new("RGBA", (W, W), (BG_TOP + (255,))), out).convert("RGB")
    # re-composite the border so it isn't clipped by the mask
    fd = ImageDraw.Draw(final)
    fd.rounded_rectangle([fx0, fy0, fx1 - 1, fy1 - 1], radius=46,
                         outline=(38, 54, 86), width=2)

    os.makedirs(OUT, exist_ok=True)
    final.save(out_path, "PNG", optimize=True)
    print("saved", out_path, os.path.getsize(out_path))


if __name__ == "__main__":
    sample = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, "yamato-dot.png")
    crop = None
    if len(sys.argv) > 3:
        crop = tuple(int(v) for v in sys.argv[3].split(","))
    grid = int(sys.argv[4]) if len(sys.argv) > 4 else 96
    build(sample, out, crop=crop, grid=grid)
