"""Custom contribution dashboard for the profile README.

Fetches the public contribution calendar (or reuses the cached JSON), computes
total / current streak / longest streak / peak day, and renders a single
animated SVG: four stat tiles, a 53-week contribution heatmap, and a wyrm
serpent that slithers across the grid eating the cells it passes over.

Usage:
    python tools/make_contrib_svg.py            # use cache if present
    python tools/make_contrib_svg.py --refresh  # re-fetch from github.com
"""
import datetime
import json
import math
import os
import random
import re
import ssl
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, "source", "contributions.json")
OUT = os.path.join(ROOT, "assets", "contrib-graph.svg")

USER = "wakeupyow3"
URL = f"https://github.com/users/{USER}/contributions"

W = 1000
H = 384
TILE_Y = 46
TILE_H = 76
TILE_GAP = 12
MARGIN_X = 24
GRID_X = 91
GRID_Y = 212
CELL = 12
PITCH = 15.5

# heat levels: 0, 1-5, 6-15, 16-30, 31+ — monochrome ramp
LEVEL_FILLS = ["#161616", "#2a2a2a", "#444444", "#787878", "#d4d4d4"]

# serpent trajectory across the heatmap
SNAKE_T = 18.0
SNAKE_STEPS = 72
SNAKE_CYCLES = 2.25
SNAKE_PHASE = -0.6
SNAKE_BASE_Y = GRID_Y + 3 * PITCH + 2.0
SNAKE_AMP = 22.0
SNAKE_X0 = -150.0
SNAKE_X1 = W + 160.0
SNAKE_SCALE = 0.78
BITE_RADIUS = 13.0
EAT_FRAC = 0.013  # fraction of the cycle for a cell to vanish once hit


def fetch():
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0", "Accept": "text/html"})
    html = urllib.request.urlopen(req, context=ctx).read().decode("utf-8", "ignore")

    id2date = {}
    for m in re.finditer(r'<td[^>]*data-date="([\d-]+)"[^>]*id="([^"]+)"', html):
        id2date[m.group(2)] = m.group(1)
    for m in re.finditer(r'<td[^>]*id="([^"]+)"[^>]*data-date="([\d-]+)"', html):
        id2date[m.group(1)] = m.group(2)

    days = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        key = m.group(1)
        if key not in id2date:
            continue
        txt = m.group(2).strip()
        n = 0 if txt.startswith("No") else int(re.match(r"(\d+)", txt).group(1))
        days[id2date[key]] = n
    return days


def load(refresh=False):
    if refresh or not os.path.exists(CACHE):
        days = fetch()
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as fh:
            json.dump(days, fh, indent=0, sort_keys=True)
    else:
        with open(CACHE, encoding="utf-8") as fh:
            days = json.load(fh)
    return days


def level(v):
    if v <= 0:
        return 0
    if v <= 5:
        return 1
    if v <= 15:
        return 2
    if v <= 30:
        return 3
    return 4


def month_name(d):
    return d.strftime("%b")


def long_date(d):
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def stats(days):
    keys = sorted(days)
    dates = [datetime.date.fromisoformat(k) for k in keys]
    vals = [days[k] for k in keys]

    total = sum(vals)
    cur = 0
    for v in reversed(vals):
        if v > 0:
            cur += 1
        else:
            break
    best = run = 0
    for v in vals:
        run = run + 1 if v > 0 else 0
        best = max(best, run)
    peak = max(vals)
    peak_date = dates[vals.index(peak)]
    cur_start = dates[len(dates) - cur] if cur else None
    active = sum(1 for v in vals if v > 0)
    avg = total / max(1, len(vals))

    return {
        "start": dates[0], "end": dates[-1], "total": total, "cur": cur,
        "best": best, "peak": peak, "peak_date": peak_date,
        "cur_start": cur_start, "active": active, "avg": avg,
        "keys": keys, "dates": dates, "vals": vals,
    }


def snake_path(t):
    """Point on the serpent's trajectory at normalised cycle time t in [0, 1]."""
    x = SNAKE_X0 + (SNAKE_X1 - SNAKE_X0) * t
    phase = 2 * math.pi * SNAKE_CYCLES * t + SNAKE_PHASE
    y = SNAKE_BASE_Y + SNAKE_AMP * math.sin(phase)
    slope = (SNAKE_AMP * 2 * math.pi * SNAKE_CYCLES * math.cos(phase)
             / (SNAKE_X1 - SNAKE_X0))
    angle = math.degrees(math.atan(slope))
    return x, y, angle


def slither_keyframes():
    lines = [f"    @keyframes slither {{"]
    for k in range(SNAKE_STEPS + 1):
        t = k / SNAKE_STEPS
        x, y, ang = snake_path(t)
        pct = t * 100
        pct_s = ("%.2f" % pct).rstrip("0").rstrip(".")
        lines.append(
            f"      {pct_s}% {{ transform: translate({x:.1f}px, {y:.1f}px) rotate({ang:.1f}deg); }}"
        )
    lines.append("    }")
    return "\n".join(lines)



def _bez(p0, p1, p2, p3, t):
    mt = 1 - t
    x = mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0]
    y = mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]
    return x, y


def build_tail_svg():
    """Tapered armored tail that flows out of the coil rim on the left and curls up."""
    segs = [
        ((-44, 26), (-60, 27.5), (-74, 29), (-88, 25)),
        ((-88, 25), (-102, 21), (-109, 8), (-106, -8)),
        ((-106, -8), (-103, -24), (-94, -36), (-81, -38)),
        ((-81, -38), (-72, -39.5), (-67, -32), (-72, -25)),
    ]
    pts = []
    for si, sg in enumerate(segs):
        for i in range(12):
            if si > 0 and i == 0:
                continue
            pts.append(_bez(*sg, i / 11.0))
    n = len(pts)
    dist = [0.0]
    for i in range(1, n):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        dist.append(dist[-1] + math.hypot(dx, dy))
    total = dist[-1]
    top, bot, mid = [], [], []
    for i, (x, y) in enumerate(pts):
        j0, j1 = max(0, i - 1), min(n - 1, i + 1)
        tx = pts[j1][0] - pts[j0][0]
        ty = pts[j1][1] - pts[j0][1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        u = dist[i] / total
        w = 1.6 + 19.4 * (1 - u) ** 1.55
        top.append((x + nx * w / 2, y + ny * w / 2))
        bot.append((x - nx * w / 2, y - ny * w / 2))
        mid.append((x, y, nx, ny, w, u))
    d = ("M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in top)
         + " L " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in reversed(bot)) + " Z")
    seam_paths, glow_dots = [], []
    for mark in (0.10, 0.23, 0.36, 0.49, 0.61, 0.73, 0.84, 0.92):
        idx = min(n - 2, max(1, int(round(mark * (n - 1)))))
        x, y, nx, ny, w, u = mid[idx]
        ax, ay = x + nx * (w / 2 - 0.5), y + ny * (w / 2 - 0.5)
        bx, by = x - nx * (w / 2 - 0.5), y - ny * (w / 2 - 0.5)
        seam_paths.append(f"M {ax:.1f} {ay:.1f} L {bx:.1f} {by:.1f}")
        if mark in (0.36, 0.61, 0.84):
            glow_dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.35" fill="#f2f2f2"/>')
    spine = " ".join(
        f"{x + nx * w * 0.30:.1f} {y + ny * w * 0.30:.1f}"
        for x, y, nx, ny, w, u in mid[2:-2]
    )
    under = " ".join(
        f"{x - nx * w * 0.34:.1f} {y - ny * w * 0.34:.1f}"
        for x, y, nx, ny, w, u in mid[2:-2]
    )
    dots = "".join(glow_dots)
    return f"""    <!-- TAIL (flows out of the coil rim, tapers and curls up) -->
    <g class="tail">
      <path d="{d}" fill="#2f2f2f" stroke="#040404" stroke-width="2.4" stroke-linejoin="round"/>
      <path d="{" ".join(seam_paths)}" fill="none" stroke="#0a0a0a" stroke-width="2" stroke-linecap="round"/>
      <polyline points="{spine}" fill="none" stroke="#6f6f6f" stroke-width="1.6" opacity="0.85" stroke-linecap="round" stroke-linejoin="round"/>
      <polyline points="{under}" fill="none" stroke="#1d1d1d" stroke-width="1.4" opacity="0.7" stroke-linecap="round" stroke-linejoin="round"/>
      {dots}
    </g>
"""


COBRA_SVG = f"""{build_tail_svg()}

    <!-- COIL RING -->
    <path fill-rule="evenodd" d="M -56 26 a 56 17 0 1 0 112 0 a 56 17 0 1 0 -112 0 Z M -35 26 a 35 8.5 0 1 0 70 0 a 35 8.5 0 1 0 -70 0 Z" fill="#2f2f2f" stroke="#040404" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 35.0 26.0 L 56.0 26.0 M 33.3 28.6 L 53.3 31.3 M 28.3 31.0 L 45.3 36.0 M 20.6 32.9 L 32.9 39.8 M 10.8 34.1 L 17.3 42.2 M 0.0 34.5 L 0.0 43.0 M -10.8 34.1 L -17.3 42.2 M -20.6 32.9 L -32.9 39.8 M -28.3 31.0 L -45.3 36.0 M -33.3 28.6 L -53.3 31.3 M -35.0 26.0 L -56.0 26.0 M -33.3 23.4 L -53.3 20.7 M -28.3 21.0 L -45.3 16.0 M -20.6 19.1 L -32.9 12.2 M -10.8 17.9 L -17.3 9.8 M -0.0 17.5 L -0.0 9.0 M 10.8 17.9 L 17.3 9.8 M 20.6 19.1 L 32.9 12.2 M 28.3 21.0 L 45.3 16.0 M 33.3 23.4 L 53.3 20.7" fill="none" stroke="#0a0a0a" stroke-width="2"/>
    <path d="" fill="none" stroke="#e8e8e8" stroke-width="2"/>
    <path d="M -53 21 C -38 10 38 10 53 21" fill="none" stroke="#838383" stroke-width="2.2" opacity="0.9"/>
    <path d="M -52 34 C -36 43 36 43 52 34" fill="none" stroke="#575757" stroke-width="2"/>

    <!-- COLLAR / MANTLE -->
    <path d="M 18 -66 C 42 -64 56 -44 52 -18 C 48 0 36 10 20 10 C 4 12 -12 5 -18 -8 C -27 -26 -18 -54 0 -64 Z" fill="#262626" stroke="#040404" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 12 -58 C 32 -58 44 -42 41 -22 C 38 -8 29 1 17 2 C 5 4 -7 -1 -11 -11 C -17 -25 -10 -48 4 -56 Z" fill="none" stroke="#4e4e4e" stroke-width="1.8"/>
    <g fill="none" stroke="#585858" stroke-width="1.6">
      <path d="M 20 -58 C 8 -50 -4 -42 -16 -34"/>
      <path d="M 22 -46 C 10 -40 -4 -32 -17 -22"/>
      <path d="M 20 -32 C 10 -28 -2 -18 -14 -10"/>
      <path d="M 16 -20 C 10 -16 2 -8 -6 -2"/>
    </g>
    <!-- collar spikes -->
    <g fill="#d6d6d6" stroke="#040404" stroke-width="2" stroke-linejoin="round">
      <path d="M 2 -64 L -34 -84 L 16 -56 Z"/>
      <path d="M -8 -48 L -54 -56 L -6 -34 Z"/>
      <path d="M -14 -30 L -60 -32 L -12 -16 Z"/>
      <path d="M -10 -12 L -52 2 L -2 2 Z"/>
      <path d="M 28 -66 L 30 -82 L 44 -60 Z"/>
    </g>

    <!-- NECK -->
    <path d="M 24 26 C 40 22 42 8 32 -2 C 22 -12 16 -20 22 -30 C 26 -36 30 -40 34 -44" fill="none" stroke="#040404" stroke-width="26" stroke-linecap="round"/>
    <path d="M 24 26 C 40 22 42 8 32 -2 C 22 -12 16 -20 22 -30 C 26 -36 30 -40 34 -44" fill="none" stroke="#373737" stroke-width="21" stroke-linecap="round"/>
    <path d="M 24 26 C 40 22 42 8 32 -2 C 22 -12 16 -20 22 -30 C 26 -36 30 -40 34 -44" fill="none" stroke="#4d4d4d" stroke-width="9" stroke-linecap="round" opacity="0.75"/>
    <path d="M 38.0 31.1 L 25.9 14.0 M 48.5 13.8 L 27.6 11.5 M 43.2 -5.0 L 26.1 7.2 M 34.5 -14.7 L 18.6 -0.9 M 30.4 -20.8 L 10.6 -13.9 M 30.4 -23.3 L 10.7 -30.8 M 32.8 -27.0 L 16.0 -39.7 M 36.4 -31.4 L 20.8 -45.5 M 40.2 -35.4 L 25.4 -50.2" fill="none" stroke="#0a0a0a" stroke-width="2.2"/>
    <path d="" fill="none" stroke="#f0f0f0" stroke-width="2.2"/>
    <!-- neck rivets + glow nodes -->
    <g fill="#bdbdbd">
      <circle cx="42" cy="17" r="1.4"/><circle cx="35" cy="0" r="1.4"/><circle cx="18" cy="-15" r="1.3"/>
      <circle cx="21" cy="-31" r="1.3"/><circle cx="28" cy="20" r="1.4"/>
    </g>
    <g fill="#ffffff">
      <circle cx="36" cy="14" r="1.5"/><circle cx="27" cy="-2" r="1.4"/><circle cx="20" cy="-24" r="1.5"/>
    </g>

    <!-- LOWER JAW -->
    <path d="M 30 -34 C 44 -25 62 -17 82 -7 L 74 2 C 56 -2 40 -12 24 -26 Z" fill="#c9c9c9" stroke="#040404" stroke-width="2.2" stroke-linejoin="round"/>
    <path d="M 34 -26 C 48 -18 62 -11 76 -3" fill="none" stroke="#5a5a5a" stroke-width="1.5"/>
    <!-- lower teeth -->
    <path d="M 42 -18 L 45 -27 L 49 -15 Z M 52 -14 L 55 -23 L 59 -11 Z M 68 -8 L 73 -22 L 76 -5 Z M 62 -10 L 65 -19 L 68 -8 Z" fill="#f2f2f2" stroke="#040404" stroke-width="1.4" stroke-linejoin="round"/>

    <!-- MOUTH INTERIOR -->
    <path d="M 32 -36 L 86 -40 L 82 -14 L 68 -6 L 46 -14 Z" fill="#080808" stroke="#040404" stroke-width="2" stroke-linejoin="round"/>
    <!-- mouth lightning -->
    <g class="bolt" filter="url(#sglow)" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 46 -30 L 60 -24 L 54 -21 L 70 -14 L 64 -11 L 78 -8"/>
    </g>

    <!-- UPPER HEAD -->
    <path d="M 14 -50 C 16 -64 30 -72 46 -68 L 62 -62 L 78 -56 L 90 -48 L 92 -39 L 80 -34 L 66 -37 L 52 -33 L 34 -34 C 22 -36 12 -42 14 -50 Z" fill="#dedede" stroke="#040404" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 22 -58 C 32 -66 46 -66 58 -60 L 72 -54 L 56 -56 L 36 -56 Z" fill="#f6f6f6"/>
    <!-- armor plate seams on skull -->
    <g fill="none" stroke="#565656" stroke-width="1.5" stroke-linecap="round">
      <path d="M 30 -64 L 36 -46 L 26 -40"/>
      <path d="M 52 -62 L 50 -48 L 42 -36"/>
      <path d="M 66 -58 L 64 -44"/>
      <path d="M 78 -54 L 74 -40"/>
      <path d="M 40 -42 L 54 -42"/>
    </g>
    <!-- upper teeth row + huge fangs -->
    <path d="M 56 -37 L 59 -29 L 62 -37 Z M 64 -38 L 67 -31 L 70 -39 Z" fill="#f4f4f4" stroke="#040404" stroke-width="1.3" stroke-linejoin="round"/>
    <path d="M 70 -39 C 71 -28 72 -16 73 -7 C 77 -20 79 -32 79 -41 Z" fill="#ffffff" stroke="#040404" stroke-width="1.6" stroke-linejoin="round"/>
    <path d="M 79 -41 C 80 -34 81 -28 82 -23 C 85 -29 87 -36 87 -43 Z" fill="#f4f4f4" stroke="#040404" stroke-width="1.5" stroke-linejoin="round"/>
    <!-- skull spikes -->
    <g fill="#e0e0e0" stroke="#040404" stroke-width="1.7" stroke-linejoin="round">
      <path d="M 28 -66 L 34 -80 L 40 -66 Z"/>
      <path d="M 46 -67 L 52 -80 L 56 -64 Z"/>
      <path d="M 64 -60 L 70 -69 L 73 -57 Z"/>
    </g>
    <!-- nostril -->
    <path d="M 82 -47 L 86 -45" stroke="#040404" stroke-width="1.5" stroke-linecap="round"/>

    <!-- EYE -->
    <path d="M 36 -56 L 50 -59 L 57 -51 L 50 -44 L 38 -46 Z" fill="#151515" stroke="#040404" stroke-width="1.8" stroke-linejoin="round"/>
    <g class="eye" filter="url(#eglow)">
      <circle cx="47" cy="-51" r="3.5" fill="#ffffff"/>
      <circle cx="47" cy="-51" r="3.5" fill="none" stroke="#6a6a6a" stroke-width="0.9"/>
    </g>
    <path d="M 32 -60 L 50 -63 L 56 -56 L 40 -57 Z" fill="#b8b8b8" stroke="#040404" stroke-width="1.6" stroke-linejoin="round"/>

    <!-- HORNS -->
    <path d="M 30 -64 C 20 -82 6 -94 -14 -100 C 0 -86 8 -72 14 -58 Z" fill="#9c9c9c" stroke="#040404" stroke-width="2.2" stroke-linejoin="round"/>
    <path d="M 14 -60 C -2 -78 -20 -90 -42 -94 C -24 -80 -12 -66 -4 -52 Z" fill="#e6e6e6" stroke="#040404" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 8 -68 C -4 -80 -18 -88 -28 -90 M 4 -62 C -6 -72 -16 -80 -24 -84 M 0 -56 C -8 -64 -16 -70 -22 -74" fill="none" stroke="#595959" stroke-width="1.5"/>

    <!-- lightning bolts -->
    <g class="bolt" filter="url(#sglow)" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 92 -46 L 100 -58 L 96 -60 L 108 -74"/>
      <path d="M 88 -26 L 102 -30 L 98 -36 L 114 -44"/>
    </g>
    <g class="bolt" style="animation-delay:-1.3s" filter="url(#sglow)" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M -22 -64 L -30 -74 L -26 -76 L -36 -88"/>
      <path d="M 48 18 L 58 14 L 54 10 L 64 4"/>
      <path d="M -42 -22 L -36 -30 L -40 -32 L -32 -42"/>
    </g>
    <!-- sparks -->
    <g fill="#eeeeee">
      <circle cx="104" cy="-62" r="1.1"/><circle cx="110" cy="-30" r="1"/><circle cx="-56" cy="-44" r="1"/>
      <circle cx="-40" cy="-68" r="1.1"/><circle cx="74" cy="-72" r="1"/><circle cx="54" cy="26" r="1"/>
      <circle cx="98" cy="-50" r="0.9"/>
    </g>"""


def build_svg(days):
    st = stats(days)
    dates, vals = st["dates"], st["vals"]
    start = dates[0]

    # --- stat tiles ---
    tile_w = (W - 2 * MARGIN_X - 3 * TILE_GAP) / 4
    tiles = [
        ("TOTAL CONTRIBUTIONS", f"{st['total']:,}", "last 365 days", "#f0f0f0"),
        ("CURRENT STREAK", f"{st['cur']}d",
         f"since {long_date(st['cur_start'])}" if st["cur_start"] else "no active streak",
         "#c8c8c8"),
        ("LONGEST STREAK", f"{st['best']}d", "all-time in window", "#a8a8a8"),
        ("PEAK DAY", f"{st['peak']}", long_date(st["peak_date"]), "#e6e6e6"),
    ]
    tile_svg = []
    for i, (tag, val, sub, color) in enumerate(tiles):
        tx = MARGIN_X + i * (tile_w + TILE_GAP)
        tile_svg.append(
            f'  <g>\n'
            f'    <rect x="{tx:.1f}" y="{TILE_Y}" width="{tile_w:.1f}" height="{TILE_H}" rx="10" '
            f'fill="#111111" stroke="#262626"/>\n'
            f'    <rect x="{tx + 12:.1f}" y="{TILE_Y + 16}" width="3" height="{TILE_H - 32}" rx="1.5" fill="{color}"/>\n'
            f'    <text x="{tx + 24:.1f}" y="{TILE_Y + 24}" class="tag">{tag}</text>\n'
            f'    <text x="{tx + 24:.1f}" y="{TILE_Y + 55}" class="val" fill="{color}">{val}</text>\n'
            f'    <text x="{tx + 24:.1f}" y="{TILE_Y + 69}" class="sub">{sub}</text>\n'
            f'  </g>'
        )

    # --- heatmap cells (cells in the serpent's path get eaten as it arrives) ---
    cells = []
    hot = []
    eaten_count = 0
    for d, v in zip(dates, vals):
        delta = (d - start).days
        col, row = divmod(delta, 7)
        x = GRID_X + col * PITCH
        y = GRID_Y + row * PITCH
        lv = level(v)
        if lv == 4:
            hot.append((x, y))
        title = f"{long_date(d)} — {v} contribution" + ("" if v == 1 else "s")

        cx, cy = x + CELL / 2, y + CELL / 2
        tc = (cx - SNAKE_X0) / (SNAKE_X1 - SNAKE_X0)
        phase = 2 * math.pi * SNAKE_CYCLES * tc + SNAKE_PHASE
        y_serpent = SNAKE_BASE_Y + SNAKE_AMP * math.sin(phase)
        bite = abs(cy - y_serpent) <= BITE_RADIUS
        cls = ""
        style = ""
        if bite:
            eaten_count += 1
            eat_at = tc * SNAKE_T
            delay = eat_at - EAT_FRAC * SNAKE_T
            cls = ' class="bite"'
            style = f' style="animation-delay:{delay:.2f}s"'
        cells.append(
            f'  <rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5" '
            f'fill="{LEVEL_FILLS[lv]}"{cls}{style}><title>{title}</title></rect>'
        )

    # --- month + weekday labels ---
    month_labels = []
    seen_month = set()
    for d in dates:
        if d.day == 1 and (d.year, d.month) not in seen_month:
            seen_month.add((d.year, d.month))
            col = (d - start).days // 7
            x = GRID_X + col * PITCH
            month_labels.append(
                f'  <text x="{x:.1f}" y="{GRID_Y - 8}" class="mon">{month_name(d)}</text>'
            )
    if not seen_month:
        month_labels.append(
            f'  <text x="{GRID_X:.1f}" y="{GRID_Y - 8}" class="mon">{month_name(start)}</text>'
        )

    weekday_labels = []
    for row, name in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        y = GRID_Y + row * PITCH + 9.5
        weekday_labels.append(
            f'  <text x="{GRID_X - 12:.1f}" y="{y:.1f}" class="wd" text-anchor="end">{name}</text>'
        )

    # --- legend ---
    legend = []
    more_w = 30
    sq_total = 5 * 14 - 4
    sq_x = W - MARGIN_X - more_w - 10 - sq_total
    legend.append(
        f'  <text x="{sq_x - 8:.1f}" y="342" class="leg" text-anchor="end">LESS</text>'
    )
    for i, fill in enumerate(LEVEL_FILLS):
        legend.append(
            f'  <rect x="{sq_x + i * 14:.1f}" y="332" width="11" height="11" rx="2.5" fill="{fill}"/>'
        )
    legend.append(
        f'  <text x="{sq_x + sq_total + 10:.1f}" y="342" class="leg">MORE</text>'
    )

    # --- stars (deterministic, faint sky specks) ---
    rnd = random.Random(7)
    stars = []
    for i in range(16):
        sx_ = rnd.uniform(30, W - 30)
        sy_ = rnd.uniform(132, 192)
        r = rnd.choice([0.7, 0.8, 1.0])
        dur = rnd.uniform(2.8, 5.2)
        delay = rnd.uniform(-5, 0)
        stars.append(
            f'  <circle cx="{sx_:.1f}" cy="{sy_:.1f}" r="{r}" fill="#d4d4d4" opacity="0.25" '
            f'class="star" style="animation-duration:{dur:.1f}s;animation-delay:{delay:.1f}s"/>'
        )

    # --- horned cobra: hooded serpent, mouth open, runes and bolts, swaying as it glides ---
    snake_svg = [
        '  <g class="snake" style="animation-delay:0s">',
        '    <g class="sway">',
        f'      <g transform="scale({SNAKE_SCALE}) translate(0,-20)">',
        COBRA_SVG,
        '      </g>',
        '    </g>',
        '  </g>',
    ]

    foot_left = (
        f"{st['avg']:.1f} contributions/day · {st['active']} active days · "
        f"peak {st['peak']} on {long_date(st['peak_date'])}"
    )
    foot_right = "夜 — one ship a day, every day."

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="wakeupyow3 contributions dashboard">
  <title>wakeupyow3 — contribution graph</title>
  <defs>
    <style>
    text {{ font-family: "JetBrains Mono", "Cascadia Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    .ttl {{ fill: #8a8a8a; font-size: 11.5px; }}
    .tag {{ fill: #9a9a9a; font-size: 9px; letter-spacing: 1.4px; }}
    .val {{ font-size: 25px; font-weight: 700; }}
    .sub {{ fill: #6e6e6e; font-size: 9.5px; }}
    .mon {{ fill: #6e6e6e; font-size: 9.5px; }}
    .wd {{ fill: #5c5c5c; font-size: 9.5px; }}
    .leg {{ fill: #6e6e6e; font-size: 8.5px; letter-spacing: 1px; }}
    .foot {{ fill: #5c5c5c; font-size: 9.5px; }}
    .hot {{ animation: pulse 2.6s ease-in-out infinite; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
    .star {{ animation: twinkle 3.6s ease-in-out infinite; }}
    @keyframes twinkle {{ 0%, 100% {{ opacity: 0.12; }} 50% {{ opacity: 0.6; }} }}
    .snake {{ animation: slither {SNAKE_T}s linear infinite; animation-fill-mode: backwards; transform-box: view-box; transform-origin: 0 0; }}
    .sway {{ animation: sway 1.3s ease-in-out infinite alternate; transform-box: view-box; transform-origin: 0 0; }}
    .tail {{ animation: tailsway 2.3s ease-in-out infinite alternate; transform-box: fill-box; transform-origin: 100% 86%; }}
    @keyframes tailsway {{
      from {{ transform: rotate(-2.4deg); }}
      to {{ transform: rotate(2.6deg); }}
    }}
    @keyframes sway {{
      from {{ transform: translateY(-1.6px); }}
      to {{ transform: translateY(1.6px); }}
    }}
    .bite {{ animation: devour {SNAKE_T}s linear infinite; }}
    @keyframes devour {{
      0% {{ opacity: 1; fill: #ffffff; }}
      0.6% {{ opacity: 1; fill: #ffffff; }}
      1.2% {{ opacity: 0; }}
      96% {{ opacity: 0; }}
      100% {{ opacity: 1; }}
    }}
    .tongue {{ animation: flick 1.6s steps(1, end) infinite; }}
    @keyframes flick {{
      0%, 52% {{ opacity: 0; transform: translateX(-14px); }}
      53%, 70% {{ opacity: 1; transform: translateX(6px); }}
      71%, 100% {{ opacity: 0; transform: translateX(-14px); }}
    }}
    .eye {{ animation: eyepulse 2.2s ease-in-out infinite; }}
    @keyframes eyepulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.62; }} }}
    .rune {{ animation: runepulse 3.2s ease-in-out infinite; }}
    @keyframes runepulse {{ 0%, 100% {{ opacity: 0.95; }} 50% {{ opacity: 0.45; }} }}
    .bolt {{ animation: bolt 2.6s steps(1, end) infinite; }}
    @keyframes bolt {{
      0%, 38% {{ opacity: 0; }}
      39%, 47% {{ opacity: 1; }}
      48%, 55% {{ opacity: 0; }}
      56%, 63% {{ opacity: 0.85; }}
      64%, 100% {{ opacity: 0; }}
    }}
{slither_keyframes()}
    </style>
    <filter id="sglow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="2.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="eglow" x="-200%" y="-200%" width="500%" height="500%">
      <feGaussianBlur stdDeviation="1.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <!-- window frame -->
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0a0a0a" stroke="#2e2e2e"/>
  <path d="M0.5 12.5a12 12 0 0 1 12-12h{W - 25}a12 12 0 0 1 12 12v17.5h-{W - 1}z" fill="#141414"/>
  <line x1="0.5" y1="29.5" x2="{W - 0.5}" y2="29.5" stroke="#2e2e2e"/>
  <circle cx="20" cy="15" r="5" fill="#e8e8e8"/>
  <circle cx="38" cy="15" r="5" fill="#8a8a8a"/>
  <circle cx="56" cy="15" r="5" fill="#4a4a4a"/>
  <text x="500" y="19.5" text-anchor="middle" class="ttl">wakeupyow@github: ~/contributions.log — last 365 days</text>

  <!-- stat tiles -->
{chr(10).join(tile_svg)}

  <!-- sky band: stars -->
{chr(10).join(stars)}

  <!-- heatmap -->
{chr(10).join(month_labels)}
{chr(10).join(weekday_labels)}
{chr(10).join(cells)}
{('  <rect x="%.1f" y="%.1f" width="%d" height="%d" rx="2.5" fill="#fafafa" class="hot"><title>%s — %d contributions</title></rect>' % (hot[-1][0], hot[-1][1], CELL, CELL, long_date(st['peak_date']), st['peak'])) if hot else ''}

  <!-- wyrm serpent -->
{chr(10).join(snake_svg)}

  <!-- legend + footer -->
{chr(10).join(legend)}
  <text x="{MARGIN_X}" y="364" class="foot">{foot_left}</text>
  <text x="{W - MARGIN_X}" y="364" class="foot" text-anchor="end">{foot_right}</text>
</svg>
"""


def main():
    refresh = "--refresh" in sys.argv
    days = load(refresh=refresh)
    svg = build_svg(days)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(svg)
    st = stats(days)
    print(
        f"saved {OUT} {os.path.getsize(OUT)} bytes | total={st['total']} "
        f"cur={st['cur']} best={st['best']} peak={st['peak']} "
        f"days={len(days)}"
    )


if __name__ == "__main__":
    main()
