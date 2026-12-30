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
SNAKE_BASE_Y = GRID_Y + 3 * PITCH + 6.0
SNAKE_AMP = 28.0
SNAKE_X0 = -150.0
SNAKE_X1 = W + 160.0
SNAKE_SCALE = 0.86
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


COBRA_SVG = """    <!-- TAIL -->
    <path d="M -100 -26 C -108 -10 -100 10 -78 20 C -64 25 -50 26 -40 24 L -43 14 C -56 17 -70 13 -82 2 C -90 -6 -93 -16 -90 -25 Z" fill="#343434" stroke="#050505" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M -96 -20 C -96 -8 -88 4 -74 11" fill="none" stroke="#7c7c7c" stroke-width="1.8" opacity="0.7"/>

    <!-- COIL RING -->
    <path fill-rule="evenodd" d="M -48 27 a 48 15 0 1 0 96 0 a 48 15 0 1 0 -96 0 Z M -31 27 a 31 6.5 0 1 0 62 0 a 31 6.5 0 1 0 -62 0 Z" fill="#343434" stroke="#050505" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M -46 22 C -34 12 34 12 46 22" fill="none" stroke="#8e8e8e" stroke-width="2.4" opacity="0.85"/>
    <path d="M -44 34 C -30 41 30 41 44 34" fill="none" stroke="#5c5c5c" stroke-width="2"/>
    <!-- coil scale ticks -->
    <g fill="none" stroke="#191919" stroke-width="1.6">
      <path d="M -30 16 q 3 4 0 8 M -18 14 q 3 4 0 8 M -6 13 q 3 4 0 8 M 6 13 q 3 4 0 8 M 18 14 q 3 4 0 8 M 30 16 q 3 4 0 8"/>
      <path d="M -24 33 q 3 4 0 8 M -12 35 q 3 4 0 8 M 0 36 q 3 4 0 8 M 12 35 q 3 4 0 8 M 24 33 q 3 4 0 8"/>
    </g>

    <!-- HOOD -->
    <path d="M 22 -56 C 48 -56 62 -38 56 -16 C 52 -2 42 6 28 6 C 14 9 0 5 -10 -6 C -22 -20 -18 -44 2 -54 Z" fill="#2c2c2c" stroke="#050505" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 16 -50 C 38 -52 52 -36 48 -18 C 46 -6 38 3 26 3 C 14 5 2 1 -4 -8 C -12 -21 -6 -42 12 -48 Z" fill="none" stroke="#585858" stroke-width="1.8"/>
    <g fill="none" stroke="#606060" stroke-width="1.7" opacity="0.95">
      <path d="M 24 -48 C 12 -42 -2 -36 -14 -32"/>
      <path d="M 26 -38 C 14 -34 0 -28 -18 -22"/>
      <path d="M 26 -28 C 16 -24 4 -16 -14 -10"/>
      <path d="M 22 -20 C 14 -16 4 -8 -6 -2"/>
    </g>
    <!-- hood edge spines -->
    <path d="M 0 -52 L -12 -64 L 10 -57 Z M -12 -38 L -28 -42 L -15 -27 Z M -14 -20 L -30 -16 L -12 -8 Z" fill="#cfcfcf" stroke="#050505" stroke-width="1.6" stroke-linejoin="round"/>
    <!-- hood runes (glowing) -->
    <g class="rune" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M -5 -44 L -5 -34 M -5 -40 L 1 -45 M -5 -37 L 0 -33"/>
      <path d="M -10 -30 L -4 -33 L 0 -27 L -6 -24 Z M -5 -33 L -5 -24"/>
      <path d="M -11 -16 L -3 -14 M -7 -19 L -7 -9 M -11 -11 L -3 -13"/>
    </g>

    <!-- NECK (outline, fill, belly ticks, dorsal spines) -->
    <path d="M 14 26 C 30 22 36 12 28 2 C 20 -8 12 -16 18 -26 C 23 -34 28 -40 34 -44" fill="none" stroke="#050505" stroke-width="25" stroke-linecap="round"/>
    <path d="M 14 26 C 30 22 36 12 28 2 C 20 -8 12 -16 18 -26 C 23 -34 28 -40 34 -44" fill="none" stroke="#3c3c3c" stroke-width="20" stroke-linecap="round"/>
    <g fill="none" stroke="#a2a2a2" stroke-width="2" stroke-linecap="round">
      <path d="M 19 22 L 25 21 M 26 16 L 32 14 M 30 9 L 36 6 M 29 2 L 35 -1 M 25 -4 L 31 -8 M 20 -10 L 26 -14 M 18 -17 L 24 -21 M 19 -24 L 25 -28 M 22 -31 L 28 -35 M 27 -38 L 32 -41"/>
    </g>
    <g fill="#cfcfcf" stroke="#050505" stroke-width="1.5" stroke-linejoin="round">
      <path d="M 22 22 L 16 29 L 29 23 Z"/>
      <path d="M 32 13 L 27 21 L 39 12 Z"/>
      <path d="M 32 4 L 26 10 L 39 2 Z"/>
      <path d="M 24 -6 L 17 -1 L 30 -8 Z"/>
      <path d="M 16 -15 L 9 -11 L 22 -19 Z"/>
      <path d="M 17 -25 L 10 -22 L 23 -30 Z"/>
    </g>

    <!-- HEAD -->
    <!-- behind horn -->
    <path d="M 32 -58 C 26 -72 18 -82 6 -90 C 14 -79 19 -68 21 -56 Z" fill="#8c8c8c" stroke="#050505" stroke-width="1.8" stroke-linejoin="round"/>
    <!-- mouth interior -->
    <path d="M 30 -38 L 72 -46 L 62 -12 L 34 -18 Z" fill="#080808" stroke="#050505" stroke-width="2" stroke-linejoin="round"/>
    <!-- tongue -->
    <g class="tongue">
      <path d="M 46 -32 C 58 -28 70 -24 82 -20 M 82 -20 L 91 -27 M 82 -20 L 90 -14" fill="none" stroke="#eeeeee" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    </g>
    <!-- lower jaw -->
    <path d="M 26 -38 C 40 -30 54 -20 64 -9 L 53 -3 C 38 -9 24 -19 16 -30 Z" fill="#a8a8a8" stroke="#050505" stroke-width="2.2" stroke-linejoin="round"/>
    <!-- lower fangs -->
    <path d="M 46 -16 L 48 -29 L 52 -13 Z M 55 -10 L 57 -22 L 60 -8 Z" fill="#ffffff" stroke="#050505" stroke-width="1.4" stroke-linejoin="round"/>
    <!-- upper head -->
    <path d="M 20 -46 C 24 -60 36 -66 47 -62 L 64 -53 L 73 -46 L 64 -41 L 49 -43 L 36 -39 L 26 -37 C 20 -39 18 -42 20 -46 Z" fill="#c2c2c2" stroke="#050505" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M 26 -52 C 33 -59 42 -60 50 -56 L 60 -50 L 49 -50 L 36 -46 Z" fill="#e4e4e4" opacity="0.9"/>
    <!-- brow ridge -->
    <path d="M 28 -56 L 43 -55 L 41 -50 L 27 -52 Z" fill="#333333"/>
    <!-- upper fangs -->
    <path d="M 53 -43 C 53 -33 55 -25 57 -18 C 60 -27 62 -37 62 -45 Z M 63 -45 C 64 -37 66 -31 67 -26 C 69 -33 71 -40 70 -46 Z" fill="#ffffff" stroke="#050505" stroke-width="1.5" stroke-linejoin="round"/>
    <!-- teeth details -->
    <path d="M 40 -42 L 42 -36 L 44 -42 Z M 34 -40 L 36 -35 L 38 -40 Z" fill="#f0f0f0"/>
    <!-- nostril -->
    <path d="M 64 -48 L 68 -46" stroke="#050505" stroke-width="1.4" stroke-linecap="round"/>
    <!-- eye -->
    <ellipse cx="36" cy="-52" rx="6.4" ry="4.2" transform="rotate(-14 36 -52)" fill="#111111" stroke="#050505" stroke-width="1.6"/>
    <g class="eye" filter="url(#eglow)">
      <circle cx="37" cy="-52" r="2.6" fill="#ffffff"/>
      <rect x="36.1" y="-55" width="1.7" height="6" rx="0.8" fill="#050505" transform="rotate(-14 37 -52)"/>
    </g>
    <!-- front horn -->
    <path d="M 23 -57 C 15 -70 4 -81 -11 -87 C 0 -76 8 -66 12 -53 Z" fill="#e0e0e0" stroke="#050505" stroke-width="2" stroke-linejoin="round"/>
    <path d="M 15 -66 C 10 -74 4 -80 -2 -83 M 11 -60 C 6 -67 1 -72 -5 -76" fill="none" stroke="#555555" stroke-width="1.4"/>
    <!-- head ridge spikes -->
    <path d="M 42 -61 L 46 -70 L 49 -59 Z M 53 -56 L 58 -63 L 60 -52 Z" fill="#d6d6d6" stroke="#050505" stroke-width="1.6" stroke-linejoin="round"/>

    <!-- lightning bolts -->
    <g class="bolt" filter="url(#sglow)" fill="none" stroke="#f7f7f7" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 62 -64 L 70 -74 L 66 -76 L 78 -88"/>
    </g>
    <g class="bolt" style="animation-delay:-1.3s" filter="url(#sglow)" fill="none" stroke="#f7f7f7" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 60 -24 L 72 -30 L 68 -34 L 82 -40"/>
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
        f'      <g transform="scale({SNAKE_SCALE}) translate(0,-26)">',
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
