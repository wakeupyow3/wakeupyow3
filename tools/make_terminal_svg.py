"""Animated terminal-window wordmark for the wakeupyow profile README.

Reference style: dark terminal title bar with three traffic lights, a shell
prompt that types `./wordmark.sh --name`, then a 7-row ASCII wordmark built
from `$` fill + `-`/`+` drop shadow, revealed with a scanline and a shine
sweep.  Pure SVG + CSS, so it animates inside a GitHub <img>.
"""
import os
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "terminal.svg")

NAME = "WAKEUPYOW"
USER = "wakeupyow"
CMD = "./wordmark.sh --name"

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

    style = f"""
    text {{ font-family: "JetBrains Mono", "Cascadia Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace; font-size: 13px; }}
    .title {{ fill: #7d8590; font-size: 12px; }}
    .prompt {{ fill: #7ee787; }}
    .path {{ fill: #79c0ff; }}
    .cmd {{ fill: #e6edf3; }}
    .front {{ fill: url(#g1); font-weight: 700; }}
    .shadow {{ fill: #26324d; }}
    .type {{ transform-box: fill-box; transform-origin: left; transform: scaleX(0);
      animation: type 10s steps({len(CMD)}) infinite; }}
    .scan {{ transform-box: fill-box; transform-origin: top; transform: scaleY(0);
      animation: scan 10s steps({len(front)}) infinite; }}
    .cur1 {{ animation: cur1 10s step-end infinite; }}
    .cur2 {{ opacity: 0; animation: cur2 10s step-end infinite, blink 1s step-end infinite; }}
    .line2 {{ opacity: 0; animation: line2 10s step-end infinite; }}
    .shine {{ animation: shine 10s ease-in-out infinite; transform: translateX(-220px); }}
    @keyframes type {{ 0%, 4% {{ transform: scaleX(0); }} 14%, 100% {{ transform: scaleX(1); }} }}
    @keyframes scan {{ 0%, 18% {{ transform: scaleY(0); }} 40%, 100% {{ transform: scaleY(1); }} }}
    @keyframes cur1 {{ 0%, 15% {{ opacity: 1; }} 16%, 100% {{ opacity: 0; }} }}
    @keyframes line2 {{ 0%, 40% {{ opacity: 0; }} 41%, 100% {{ opacity: 1; }} }}
    @keyframes cur2 {{ 0%, 40% {{ opacity: 0; }} 41%, 100% {{ opacity: 1; }} }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    @keyframes shine {{ 0%, 44% {{ transform: translateX(-220px); }} 62%, 100% {{ transform: translateX({art_w + 220:.0f}px); }} }}
    """

    art_join = "\n    ".join(art_lines)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{USER} wordmark">
  <title>{USER} — ./wordmark.sh --name</title>
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="{art_w:.0f}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#f0f6fc"/>
      <stop offset="0.45" stop-color="#b9e6df"/>
      <stop offset="0.75" stop-color="#f0f6fc"/>
      <stop offset="1" stop-color="#e6edf3"/>
    </linearGradient>
    <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.6"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="cmdclip">
      <rect class="type" x="{cmd_x:.1f}" y="44" width="{cmd_w:.1f}" height="24"/>
    </clipPath>
    <clipPath id="artclip">
      <rect class="scan" x="{RAND}" y="{art_y - ZH:.1f}" width="{art_w:.1f}" height="{art_h + 12:.1f}"/>
    </clipPath>
    <mask id="sheenmask">
      <g fill="#fff">
        {''.join(l.replace('class="front"', '') for l in art_lines if 'class="front"' in l)}
      </g>
    </mask>
    <style>{style}</style>
  </defs>

  <!-- window -->
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="#0d1117" stroke="#30363d"/>
  <path d="M0.5 12.5a12 12 0 0 1 12-12h{width - 25}a12 12 0 0 1 12 12v19.5h-{width - 1}z" fill="#161b22"/>
  <line x1="0.5" y1="32.5" x2="{width - 0.5}" y2="32.5" stroke="#30363d"/>
  <circle cx="20" cy="16.5" r="6" fill="#ff5f57"/>
  <circle cx="40" cy="16.5" r="6" fill="#febc2e"/>
  <circle cx="60" cy="16.5" r="6" fill="#28c840"/>
  <text x="{width / 2:.1f}" y="21" text-anchor="middle" class="title">{USER}@github: ~/wordmark.sh --name</text>

  <!-- prompt + typed command -->
  <text x="{RAND}" y="{line1_y}" textLength="{prompt_w:.1f}" lengthAdjust="spacing" xml:space="preserve"><tspan class="prompt">{USER}@github</tspan><tspan class="cmd">:</tspan><tspan class="path">~</tspan><tspan class="cmd">$ </tspan></text>
  <g clip-path="url(#cmdclip)">
    <text x="{cmd_x:.1f}" y="{line1_y}" class="cmd" textLength="{cmd_w:.1f}" lengthAdjust="spacing" xml:space="preserve">{esc(CMD)}</text>
  </g>
  <rect class="cur1" x="{cmd_x + cmd_w + 3:.1f}" y="{line1_y - 12}" width="8" height="15" fill="#e6edf3"/>

  <!-- scanline print -->
  <g clip-path="url(#artclip)">
    {art_join}
    <g mask="url(#sheenmask)"><rect class="shine" x="{RAND - 80}" y="{art_y - ZH:.1f}" width="160" height="{art_h + 12:.1f}" fill="url(#sheen)"/></g>
  </g>

  <!-- idle prompt -->
  <text x="{RAND}" y="{line2_y}" class="line2" textLength="{prompt_w:.1f}" lengthAdjust="spacing" xml:space="preserve"><tspan class="prompt">{USER}@github</tspan><tspan class="cmd">:</tspan><tspan class="path">~</tspan><tspan class="cmd">$ </tspan></text>
  <rect class="cur2" x="{RAND + prompt_w + 2:.1f}" y="{line2_y - 12}" width="8" height="15" fill="#e6edf3"/>
</svg>
'''
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print("saved", out_path, len(svg), "bytes; art", cols, "cols x", len(front), "rows;",
          width, "x", height)


if __name__ == "__main__":
    build()
