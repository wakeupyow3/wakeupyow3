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
SNAKE_BASE_Y = GRID_Y + 3 * PITCH + CELL / 2
SNAKE_AMP = 42.0
SNAKE_X0 = -170.0
SNAKE_X1 = W + 190.0
SNAKE_SEGMENTS = 22
SEG_DELAY = 0.105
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


HEAD_SVG = """      <g filter="url(#sglow)">
        <path d="M -6 -11 C -16 -24 -30 -33 -46 -32 C -32 -26 -20 -16 -12 -6 Z" fill="#cfcfcf" stroke="#0a0a0a" stroke-width="1.2" stroke-linejoin="round"/>
        <path d="M -8 -6 C -20 -16 -34 -22 -48 -20 C -34 -16 -22 -9 -12 -2 Z" fill="#8f8f8f" stroke="#0a0a0a" stroke-width="1.1" stroke-linejoin="round"/>
        <path d="M -10 -4 L -27 -9 L -18 -1 L -30 4 L -16 5 L -25 13 L -7 8 Z" fill="#b5b5b5" stroke="#0a0a0a" stroke-width="1.2" stroke-linejoin="round"/>
        <path d="M -8 8 L 10 9 L 28 12 L 37 9 L 29 16 L 9 17 L -8 13 Z" fill="#bdbdbd" stroke="#0a0a0a" stroke-width="1.3" stroke-linejoin="round"/>
        <path d="M 2 4 L 34 5 L 34 10 L 10 9 Z" fill="#0a0a0a"/>
        <path d="M -13 -2 L -9 -13 L 4 -15 L 18 -12 L 30 -6 L 39 -1 L 30 2 L 16 4 L 2 5 L -12 5 Z" fill="#f0f0f0" stroke="#0a0a0a" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M 2 -12 L 15 -8 L 13 -5 L 1 -9 Z" fill="#3a3a3a"/>
        <path d="M 18 4 L 20 9 L 22 4 Z M 26 4 L 28 8 L 30 4 Z M 10 10 L 12 5 L 14 10 Z M 20 11 L 22 6 L 24 11 Z" fill="#ffffff"/>
        <path d="M 33 -2 L 36 -1" stroke="#0a0a0a" stroke-width="1"/>
        <circle cx="11" cy="-5" r="3" fill="#ffffff" filter="url(#eglow)"/>
        <rect x="10.2" y="-8" width="1.6" height="6" rx="0.8" fill="#0a0a0a" transform="rotate(8 11 -5)"/>
        <g class="tongue">
          <path d="M 30 7 L 44 7 M 44 7 L 56 2 M 44 7 L 56 12" fill="none" stroke="#efefef" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        </g>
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
        bite = abs(cy - y_serpent) <= 9.0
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

    # --- wyrm serpent: tapered body segments following the path, head drawn last (on top) ---
    snake_svg = []
    for i in range(1, SNAKE_SEGMENTS + 1):
        f = (1.0 - i / (SNAKE_SEGMENTS + 1)) ** 0.8
        shade = int(round(235 - (i - 1) / max(1, SNAKE_SEGMENTS - 1) * 150))
        shade = max(70, min(235, shade))
        col = f"#{shade:02x}{shade:02x}{shade:02x}"
        parts = [
            f'      <ellipse cx="0" cy="0" rx="9.0" ry="7.6" fill="{col}" stroke="#0a0a0a" stroke-width="1.5"/>',
            f'      <path d="M -3.6 0 L 0 -3.6 L 3.6 0 L 0 3.6 Z" fill="none" stroke="#0a0a0a" stroke-width="1" opacity="0.6"/>',
        ]
        if i % 2 == 0:
            parts.append(
                '      <path d="M -3.4 -7.6 L 0 -15.5 L 3.4 -7.6 Z" fill="#d8d8d8" stroke="#0a0a0a" stroke-width="1" stroke-linejoin="round"/>'
            )
        delay = i * SEG_DELAY
        snake_svg.append(
            f'  <g class="snake" style="animation-delay:{delay:.3f}s">\n'
            f'    <g transform="scale({f:.2f})">\n'
            + "\n".join(parts) + "\n"
            f'    </g>\n'
            f'  </g>'
        )
    snake_svg.append(
        f'  <g class="snake" style="animation-delay:0s">\n'
        f'    <g transform="scale(1.1)">\n'
        f"{HEAD_SVG}\n"
        f'    </g>\n'
        f'  </g>'
    )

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
    .bite {{ animation: devour {SNAKE_T}s linear infinite; }}
    @keyframes devour {{
      0% {{ opacity: 1; fill: #ffffff; }}
      0.6% {{ opacity: 1; fill: #ffffff; }}
      1.2% {{ opacity: 0; }}
      96% {{ opacity: 0; }}
      100% {{ opacity: 1; }}
    }}
    .tongue {{ animation: flick 1.5s steps(1, end) infinite; }}
    @keyframes flick {{
      0%, 55% {{ opacity: 0; transform: translateX(-10px); }}
      56%, 72% {{ opacity: 1; transform: translateX(4px); }}
      73%, 100% {{ opacity: 0; transform: translateX(-10px); }}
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
