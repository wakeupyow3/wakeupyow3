"""Generate assets/whoami.svg — monochrome neofetch terminal card."""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "whoami.svg")

ROWS = [
    ("user", "wakeupyow · wakeupyow3"),
    ("role", "security engineer / red team / reverse engineer"),
    ("stack", "offensive sec · AI red team · systems · full-stack"),
    ("shell", "bash, powershell, luau, too much C++"),
    ("weapon", "calipers, a debugger, and a very fast keyboard"),
    ("theme", "夜 — yamato"),
]

W = 880
HEADER = 30
PROMPT_Y = 62
ROW0_Y = 92
ROW_DY = 25
H = ROW0_Y + ROW_DY * (len(ROWS) - 1) + 26

row_svg = []
for i, (label, value) in enumerate(ROWS):
    y = ROW0_Y + i * ROW_DY
    row_svg.append(
        f'  <text x="30" y="{y}" class="lbl">{label}</text>\n'
        f'  <text x="150" y="{y}" class="val">{value}</text>'
    )
rows = "\n".join(row_svg)

# approximate end of the prompt line for the cursor block (14px monospace ≈ 8.43px/ch)
prompt_plain = "wakeupyow@github:~$ neofetch --profile"
cursor_x = 30 + int(len(prompt_plain) * 8.45) + 4

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="wakeupyow@github neofetch profile">
  <style>
    text {{ font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; font-size: 14px; }}
    .lbl {{ fill: #6e6e6e; }}
    .val {{ fill: #ededed; }}
    .hdr {{ fill: #5c5c5c; font-size: 11.5px; letter-spacing: 0.4px; }}
    .cursor {{ animation: blink 1.06s steps(1, end) infinite; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .scan {{ animation: scan 5.5s linear infinite; }}
    @keyframes scan {{ from {{ transform: translateY(0); }} to {{ transform: translateY({H - 28}px); }} }}
    @media (prefers-reduced-motion: reduce) {{ .cursor, .scan {{ animation: none; }} }}
  </style>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="#0c0c0c" stroke="#262626"/>
  <path d="M 0.5 30 H {W - 0.5}" stroke="#1e1e1e"/>
  <circle cx="20" cy="15.5" r="4" fill="#333333"/>
  <circle cx="34" cy="15.5" r="4" fill="#272727"/>
  <circle cx="48" cy="15.5" r="4" fill="#1d1d1d"/>
  <text x="{W // 2}" y="19.5" text-anchor="middle" class="hdr">wakeupyow@github — neofetch</text>

  <line x1="0.5" y1="30" x2="{W - 0.5}" y2="30" stroke="#1a1a1a" stroke-width="1"/>

  <g>
    <rect x="29" y="18" width="{W - 58}" height="1" fill="#ffffff" opacity="0.02" class="scan"/>
    <text x="30" y="{PROMPT_Y}"><tspan fill="#7a7a7a">wakeupyow@github:~</tspan><tspan fill="#cfcfcf">$</tspan><tspan fill="#ffffff" font-weight="600"> neofetch --profile</tspan><tspan class="cursor" fill="#f2f2f2">_</tspan></text>
  </g>

{rows}
</svg>
'''

io.open(OUT, "w", encoding="utf-8", newline="\n").write(svg)
print("saved", OUT, len(svg), "bytes")
