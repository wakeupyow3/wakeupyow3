"""Custom contribution dashboard for the profile README.

Fetches the public contribution calendar (or reuses the cached JSON), computes
total / current streak / longest streak / peak day, and renders a single
animated SVG: four stat tiles, a 53-week contribution heatmap, and small jets
crossing the sky band with contrails.

Usage:
    python tools/make_contrib_svg.py            # use cache if present
    python tools/make_contrib_svg.py --refresh  # re-fetch from github.com
"""
import datetime
import json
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


TRAIL_GRAD = """    <linearGradient id="trail{i}" x1="-170" y1="0" x2="-16" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{c}" stop-opacity="0"/>
      <stop offset="1" stop-color="{c}" stop-opacity="0.55"/>
    </linearGradient>"""

JET_PATH = (
    "M 22 0 L 12 -2.2 L 2 -2.8 L -7 -12 L -11 -12 L -6 -2.8 "
    "L -13 -2.3 L -18 -7 L -21 -7 L -17 -1.8 L -21 0 L -17 1.8 "
    "L -21 7 L -18 7 L -13 2.3 L -6 2.8 L -11 12 L -7 12 "
    "L 2 2.8 L 12 2.2 Z"
)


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

    # --- heatmap cells ---
    cells = []
    hot = []
    for d, v in zip(dates, vals):
        delta = (d - start).days
        col, row = divmod(delta, 7)
        x = GRID_X + col * PITCH
        y = GRID_Y + row * PITCH
        lv = level(v)
        if lv == 4:
            hot.append((x, y))
        title = f"{long_date(d)} — {v} contribution" + ("" if v == 1 else "s")
        cells.append(
            f'  <rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5" '
            f'fill="{LEVEL_FILLS[lv]}"><title>{title}</title></rect>'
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
    leg_x = W - MARGIN_X - 6 * 14 + 3  # 5 squares + MORE text baked below
    legend = []
    sx = W - MARGIN_X - 5 * 14 + 3 - 66
    # simpler explicit layout anchored to right edge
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

    # --- stars (deterministic) ---
    rnd = random.Random(7)
    stars = []
    for i in range(16):
        sx_ = rnd.uniform(30, W - 30)
        sy_ = rnd.uniform(130, 190)
        r = rnd.choice([0.7, 0.8, 1.0])
        dur = rnd.uniform(2.8, 5.2)
        delay = rnd.uniform(-5, 0)
        stars.append(
            f'  <circle cx="{sx_:.1f}" cy="{sy_:.1f}" r="{r}" fill="#d4d4d4" opacity="0.25" '
            f'class="star" style="animation-duration:{dur:.1f}s;animation-delay:{delay:.1f}s"/>'
        )

    # --- planes ---
    planes = [
        # y, color, dur, delay, scale, reverse, gun base delay
        (146, "#f0f0f0", 26, -6, 1.0, False, -0.05),
        (163, "#8a8a8a", 33, -21, 0.9, True, -0.55),
        (176, "#c9c9c9", 30, -17, 0.72, False, -1.05),
    ]
    plane_svg = []
    gun_css = []
    shot_durs = 2.2
    for i, (py, color, dur, delay, sc, rev, base) in enumerate(planes, 1):
        cls = "rev" if rev else "fwd"
        dy = GRID_Y + 6 - py
        gun_css.append(
            f'    @keyframes bolt{i} {{\n'
            f'      0% {{ transform: translateY(4px); opacity: 0; }}\n'
            f'      1% {{ opacity: 1; }}\n'
            f'      20% {{ transform: translateY({dy - 20}px); opacity: 1; }}\n'
            f'      22%, 100% {{ transform: translateY({dy - 20}px); opacity: 0; }}\n'
            f'    }}\n'
            f'    @keyframes spark{i} {{\n'
            f'      0%, 18% {{ opacity: 0; transform: scale(0.2); }}\n'
            f'      22% {{ opacity: 1; transform: scale(1.05); }}\n'
            f'      36% {{ opacity: 0; transform: scale(2.4); }}\n'
            f'      100% {{ opacity: 0; transform: scale(2.4); }}\n'
            f'    }}\n'
            f'    @keyframes flash{i} {{\n'
            f'      0%, 19% {{ opacity: 0; }}\n'
            f'      22% {{ opacity: 0.95; }}\n'
            f'      40%, 100% {{ opacity: 0; }}\n'
            f'    }}\n'
            f'    @keyframes muzzle{i} {{\n'
            f'      0% {{ opacity: 0; }}\n'
            f'      1.5% {{ opacity: 1; }}\n'
            f'      5%, 100% {{ opacity: 0; }}\n'
            f'    }}'
        )
        shots = []
        for j, dx in enumerate([0, 5, -4, 7, -7]):
            sdelay = base - j * 0.13
            shots.append(
                f'      <g transform="translate({dx} 0)">\n'
                f'        <circle cx="0" cy="4" r="2.8" fill="{color}" filter="url(#fglow)" '
                f'style="animation:muzzle{i} {shot_durs}s linear infinite;animation-delay:{sdelay:.2f}s"/>\n'
                f'        <line x1="0" y1="0" x2="0" y2="20" stroke="{color}" stroke-width="2.4" stroke-linecap="round" '
                f'filter="url(#fglow)" '
                f'style="animation:bolt{i} {shot_durs}s linear infinite;animation-delay:{sdelay:.2f}s"/>\n'
                f'        <circle cx="0" cy="{dy}" r="3.2" fill="{color}" filter="url(#fglow)" '
                f'style="animation:flash{i} {shot_durs}s linear infinite;animation-delay:{sdelay:.2f}s"/>\n'
                f'        <circle cx="0" cy="{dy}" r="4.6" fill="none" stroke="{color}" stroke-width="1.8" class="sp" '
                f'filter="url(#fglow)" '
                f'style="animation:spark{i} {shot_durs}s linear infinite;animation-delay:{sdelay:.2f}s"/>\n'
                f'      </g>'
            )
        inner = []
        if rev:
            inner.append('      <g transform="scale(-1 1)">')
            pad = "        "
        else:
            pad = "      "
        inner.append(f'{pad}<line x1="-170" y1="0" x2="-16" y2="0" stroke="url(#trail{i})" stroke-width="1.6" stroke-linecap="round"/>')
        inner.append(f'{pad}<use href="#jet" fill="{color}" transform="scale({sc})"/>')
        inner.append(f'{pad}<circle cx="-14" cy="0" r="1.3" fill="#ffffff" class="blink"/>')
        inner.extend(shots)
        if rev:
            inner.append('      </g>')
        plane_svg.append(
            f'  <g transform="translate(0 {py})">\n'
            f'    <g class="plane {cls}" style="animation-duration:{dur}s;animation-delay:{delay}s">\n'
            + "\n".join(inner) + "\n"
            f'    </g>\n'
            f'  </g>'
        )

    trails = "\n".join(
        TRAIL_GRAD.format(i=i, c=c)
        for i, (_, c, *_rest) in enumerate(planes, 1)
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
    .blink {{ animation: blink 1.4s steps(1, end) infinite; }}
    @keyframes blink {{ 0%, 60% {{ opacity: 1; }} 61%, 100% {{ opacity: 0.15; }} }}
    .plane {{ animation-name: flyR; animation-timing-function: linear; animation-iteration-count: infinite; }}
    .plane.rev {{ animation-name: flyL; }}
    .spark, .sp {{ transform-box: fill-box; transform-origin: center; }}
    @keyframes flyR {{
      0%   {{ transform: translate(-180px, 4px); }}
      25%  {{ transform: translate(160px, -4px); }}
      50%  {{ transform: translate(500px, 3px); }}
      75%  {{ transform: translate(840px, -3px); }}
      100% {{ transform: translate(1180px, 3px); }}
    }}
    @keyframes flyL {{
      0%   {{ transform: translate(1180px, 3px); }}
      25%  {{ transform: translate(840px, -3px); }}
      50%  {{ transform: translate(500px, 3px); }}
      75%  {{ transform: translate(160px, -4px); }}
      100% {{ transform: translate(-180px, 4px); }}
    }}
{chr(10).join(gun_css)}
    </style>
{trails}
    <filter id="fglow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <g id="jet"><path d="{JET_PATH}"/></g>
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

  <!-- sky band: stars + planes -->
{chr(10).join(stars)}
{chr(10).join(plane_svg)}

  <!-- heatmap -->
{chr(10).join(month_labels)}
{chr(10).join(weekday_labels)}
{chr(10).join(cells)}
{('  <rect x="%.1f" y="%.1f" width="%d" height="%d" rx="2.5" fill="#fafafa" class="hot"><title>%s — %d contributions</title></rect>' % (hot[-1][0], hot[-1][1], CELL, CELL, long_date(st['peak_date']), st['peak'])) if hot else ''}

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
