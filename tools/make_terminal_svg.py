"""Monochrome terminal-window wordmark for the wakeupyow profile README.

Static 7-row ASCII wordmark built from `$` fill + `-`/`+` drop shadow.
No sweep, no shine band: the glyphs stay still while bright four-point
sparkles bling across the wordmark on a 4-second cycle. The terminal itself
is animated like a live typing session: the command types itself out,
clears, and retypes in a 9-second loop, the cursor blinks on the idle
prompt, title dots breathe, and a faint scanline drifts down the window.
Pure SVG + CSS, so it animates inside a GitHub <img>.
"""
import os
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "terminal.svg")

NAME = "WAKEUPYOW"
USER = "wakeupyow"
CMD = "./wordmark.sh --name"
BLING_T = 4.0   # sparkle cycle length
TYPE_T = 9.0    # command type / hold / clear cycle length

# 7-row block font, 8 columns per glyph
FONT = {
    "W": ["##....##", "##....##", "##....##", "##.##.##",
          "##.##.##", "###..###", "##....##"],
    "A": [".######.", "##....##", "##....##", "########",
          "##....##", "##....##", "##....##"],
    "K": ["##....##", "##...##.", "##..##..", "#####...",
          "##..##..", "##...##.", "##....##"],
    "E": ["########", "##......", "##......", "######..",
          "##......", "##......", "########"],
    "U": ["##....##", "##....##", "##....##", "##....##",
          "##....##", "##....##", ".######."],
    "P": ["#######.", "##....##", "##....##", "#######.",
          "##......", "##......", "##......"],
    "Y": ["##....##", "##....##", ".##..##.", "..####..",
          "...##...", "...##...", "...##..."],
    "O": [".######.", "##....##", "##....##", "##....##",
          "##....##", "##....##", ".######."],
}
GAP = 2

ZW = 8.8          # monospace cell width
ZH = 15.5         # line height
RAND = 34


def build_raster(text):
    h = 7
    rows = [""] * h
    for i, ch in enumerate(text):
        g = FONT[ch]
        for z in range(h):
            rows[z] += g[z] + ("." * GAP if i < len(text) - 1 else "")
    width = len(rows[0]) + 1
    rows = [r + "." for r in rows] + ["." * width]
    return rows


def filled(raster, z, s):
    return 0 <= z < len(raster) and 0 <= s < len(raster[0]) and raster[z][s] == "#"


def to_ascii(raster):
    front, shadow = [], []
    for z in range(len(raster)):
        v, sh = "", ""
        for s in range(len(raster[0])):
            if filled(raster, z, s):
                v += "$"
                sh += " "
            elif filled(raster, z - 1, s - 1):
                v += " "
                sh += "+" if (filled(raster, z - 1, s) or filled(raster, z, s - 1)) else "-"
            else:
                v += " "
                sh += " "
        front.append(v)
        shadow.append(sh)
    return front, shadow


def esc(t):
    return escape(t)


def build(out_path=OUT):
    front, shadow = to_ascii(build_raster(NAME))
    cols = len(front[0])
    art_w = cols * ZW
    art_h = len(front) * ZH

    width = int(art_w + 2 * RAND)
    line1_y = 62
    art_y = 92
    line2_y = art_y + art_h + 30
    height = int(line2_y + 26)

    prompt = f"{USER}@github:"
    prompt_w = len(prompt + "~$ ") * ZW
    cmd_x = RAND + prompt_w
    cmd_w = len(CMD) * ZW

    art_lines = []
    for i, (v, sh) in enumerate(zip(front, shadow)):
        y = art_y + i * ZH
        if sh.strip():
            art_lines.append(
                f'<text x="{RAND}" y="{y:.1f}" class="shadow" textLength="{art_w:.1f}" '
                f'lengthAdjust="spacing" xml:space="preserve">{esc(sh)}</text>')
        if v.strip():
            art_lines.append(
                f'<text x="{RAND}" y="{y:.1f}" class="front" textLength="{art_w:.1f}" '
                f'lengthAdjust="spacing" xml:space="preserve">{esc(v)}</text>')

    # bright sparkle positions: (art-fraction x, y, radius, peak offset in seconds)
    # peaks spread evenly across the 4s cycle so the bling keeps moving
    sparkle_specs = [
        (0.085, 84.0, 10.5, 0.34),
        (0.235, 176.0, 8.4, 0.90),
        (0.405, 86.0, 11.5, 1.44),
        (0.560, 160.0, 8.8, 1.96),
        (0.720, 78.0, 10.2, 2.50),
        (0.860, 142.0, 8.6, 3.02),
        (0.945, 92.0, 9.2, 3.48),
    ]
    sparkles = []
    for fx, sy, rad, peak in sparkle_specs:
        sx = RAND + fx * art_w
        r = rad
        q = rad * 0.17
        path = (f"M 0 {-r:.2f} L {q:.2f} {-q:.2f} L {r:.2f} 0 L {q:.2f} {q:.2f} "
                f"L 0 {r:.2f} L {-q:.2f} {q:.2f} L {-r:.2f} 0 L {-q:.2f} {-q:.2f} Z")
        # twinkle peaks at 0.28s into its own cycle; negative delay aligns it
        # with its scheduled peak offset.
        peak_w = 0.28
        delay = (peak - peak_w) % BLING_T
        if delay > 0:
            delay -= BLING_T
        sparkles.append(
            f'<g transform="translate({sx:.1f} {sy:.1f})">'
            f'<g class="spark" style="animation-delay:{delay:.2f}s" filter="url(#sparkglow)">'
            f'<circle r="{rad * 0.62:.2f}" fill="#ffffff" opacity="0.45"/>'
            f'<path d="{path}" fill="#ffffff"/></g></g>')
    sparkle_join = "\n    ".join(sparkles)

    style = f"""
    text {{ font-family: "JetBrains Mono", "Cascadia Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace; font-size: 13px; }}
    .title {{ fill: #8a8a8a; font-size: 12px; }}
    .prompt {{ fill: #e8e8e8; }}
    .path {{ fill: #9a9a9a; }}
    .cmd {{ fill: #e8e8e8; }}
    .front {{ fill: url(#g1); font-weight: 700; }}
    .shadow {{ fill: #4a4a4a; }}
    .spark {{ opacity: 0; transform-box: fill-box; transform-origin: center; animation: twinkle {BLING_T}s ease-in-out infinite; }}
    @keyframes twinkle {{
      0%, 4% {{ opacity: 0; transform: scale(0.2) rotate(0deg); }}
      6.5% {{ opacity: 1; transform: scale(1.32) rotate(16deg); }}
      9% {{ opacity: 0.95; transform: scale(1.0) rotate(32deg); }}
      13%, 100% {{ opacity: 0; transform: scale(0.2) rotate(48deg); }}
    }}
    .typeclip {{ animation: type {TYPE_T}s steps({len(CMD)}, end) infinite; }}
    @keyframes type {{
      0%, 2% {{ width: 0; }}
      15% {{ width: {cmd_w + 2:.1f}px; }}
      88% {{ width: {cmd_w + 2:.1f}px; }}
      91%, 100% {{ width: 0; }}
    }}
    .cursor {{ animation: blink 1.06s steps(1, end) infinite; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .dot {{ animation: breathe 3.2s ease-in-out infinite; }}
    .d2 {{ animation-delay: 0.35s; }}
    .d3 {{ animation-delay: 0.70s; }}
    @keyframes breathe {{ 0%, 100% {{ opacity: 0.55; }} 50% {{ opacity: 1; }} }}
    .scan {{ animation: scan 5.5s linear infinite; opacity: 0; }}
    @keyframes scan {{
      0% {{ transform: translateY(0px); opacity: 0; }}
      6% {{ opacity: 0.5; }}
      90% {{ opacity: 0.35; }}
      100% {{ transform: translateY({height - 42}px); opacity: 0; }}
    }}
    .term:hover .spark {{ animation-duration: 1.4s; }}
    @media (prefers-reduced-motion: reduce) {{
      .spark, .cursor, .typeclip, .dot, .scan {{ animation: none; }}
      .spark {{ opacity: 0; }}
      .typeclip {{ width: {cmd_w + 2:.1f}px; }}
      .cursor {{ opacity: 1; }}
      .scan {{ opacity: 0; }}
    }}
    """

    art_join = "\n    ".join(art_lines)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" class="term" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{USER} wordmark">
  <title>{USER} — ./wordmark.sh --name</title>
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="{art_w:.0f}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#e6e6e6"/>
      <stop offset="0.16" stop-color="#9a9a9a"/>
      <stop offset="0.30" stop-color="#ffffff"/>
      <stop offset="0.48" stop-color="#6c6c6c"/>
      <stop offset="0.66" stop-color="#f0f0f0"/>
      <stop offset="0.83" stop-color="#7e7e7e"/>
      <stop offset="1" stop-color="#dedede"/>
    </linearGradient>
    <linearGradient id="scanline" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.16"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="typeclip">
      <rect class="typeclip" x="{cmd_x - 2:.1f}" y="{line1_y - 16}" width="0" height="24"/>
    </clipPath>
    <filter id="sparkglow" x="-200%" y="-200%" width="500%" height="500%">
      <feGaussianBlur stdDeviation="2.8" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <style>{style}</style>
  </defs>

  <!-- window -->
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="#0a0a0a" stroke="#2e2e2e"/>
  <path d="M0.5 12.5a12 12 0 0 1 12-12h{width - 25}a12 12 0 0 1 12 12v19.5h-{width - 1}z" fill="#141414"/>
  <line x1="0.5" y1="32.5" x2="{width - 0.5}" y2="32.5" stroke="#2e2e2e"/>
  <circle class="dot d1" cx="20" cy="16.5" r="6" fill="#e8e8e8"/>
  <circle class="dot d2" cx="40" cy="16.5" r="6" fill="#8a8a8a"/>
  <circle class="dot d3" cx="60" cy="16.5" r="6" fill="#4a4a4a"/>
  <text x="{width / 2:.1f}" y="21" text-anchor="middle" class="title">{USER}@github: ~/wordmark.sh --name</text>

  <!-- prompt + self-typing command -->
  <text x="{RAND}" y="{line1_y}" textLength="{prompt_w:.1f}" lengthAdjust="spacing" xml:space="preserve"><tspan class="prompt">{USER}@github</tspan><tspan class="cmd">:</tspan><tspan class="path">~</tspan><tspan class="cmd">$ </tspan></text>
  <g clip-path="url(#typeclip)"><text x="{cmd_x:.1f}" y="{line1_y}" class="cmd" textLength="{cmd_w:.1f}" lengthAdjust="spacing" xml:space="preserve">{esc(CMD)}</text></g>

  <!-- static wordmark + bright bling only, no sweep -->
  <g>
    {art_join}
    {sparkle_join}
  </g>

  <!-- idle prompt -->
  <text x="{RAND}" y="{line2_y}" textLength="{prompt_w:.1f}" lengthAdjust="spacing" xml:space="preserve"><tspan class="prompt">{USER}@github</tspan><tspan class="cmd">:</tspan><tspan class="path">~</tspan><tspan class="cmd">$ </tspan></text>
  <rect class="cursor" x="{RAND + prompt_w + 2:.1f}" y="{line2_y - 12}" width="8" height="15" fill="#e8e8e8"/>

  <!-- faint drifting scanline -->
  <rect class="scan" x="1" y="34" width="{width - 2}" height="2" fill="url(#scanline)"/>
</svg>
'''
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print("saved", out_path, len(svg), "bytes; art", cols, "cols x", len(front), "rows;",
          width, "x", height)


if __name__ == "__main__":
    build()
