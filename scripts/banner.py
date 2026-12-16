import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "banner.svg"
W, H = 1200, 320
LAYERS = [4, 6, 6, 5, 2]
NET_X0, NET_X1, NET_Y0, NET_Y1 = 800, 1140, 40, 280


def network(rng):
    nodes = []
    for i, n in enumerate(LAYERS):
        x = NET_X0 + i * (NET_X1 - NET_X0) / (len(LAYERS) - 1)
        step = (NET_Y1 - NET_Y0) / (n + 1)
        nodes.append([(x, NET_Y0 + step * (j + 1)) for j in range(n)])

    edges, pulses = [], []
    for i in range(len(LAYERS) - 1):
        for a in nodes[i]:
            for b in nodes[i + 1]:
                w = rng.random()
                edges.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                             f'stroke-opacity="{0.08 + 0.3 * w:.2f}"/>')

    for k in range(26):
        path = [rng.choice(nodes[0])]
        for layer in nodes[1:]:
            path.append(rng.choice(layer))
        pts = ";".join(f"{x:.1f},{y:.1f}" for x, y in path)
        xs = ";".join(f"{x:.1f}" for x, _ in path)
        ys = ";".join(f"{y:.1f}" for _, y in path)
        dur = 3.2 + rng.random() * 1.6
        begin = rng.random() * 6
        pulses.append(
            f'<circle r="3" fill="#7FD1F0" filter="url(#glow)" opacity="0">'
            f'<animate attributeName="cx" values="{xs}" dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="cy" values="{ys}" dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1;1;0" dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f'</circle>'
        )

    circles = []
    for i, layer in enumerate(nodes):
        for j, (x, y) in enumerate(layer):
            d = (i * 0.35 + j * 0.15) % 3
            circles.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" class="node" style="animation-delay:{d:.2f}s"/>'
            )
    return "".join(edges), "".join(pulses), "".join(circles)


def loss_curve(rng):
    x0, x1, y0, y1 = 70, 560, 292, 236
    pts = []
    for i in range(61):
        t = i / 60
        v = math.exp(-4.2 * t) + 0.05 * (rng.random() - 0.5) * (1 - t * 0.7)
        pts.append((x0 + t * (x1 - x0), y1 + (1 - min(max(v, 0), 1)) * (y0 - y1 - 4)))
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def render():
    rng = random.Random(7)
    profile = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
    edges, pulses, nodes = network(rng)
    loss = loss_curve(rng)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0D1117"/><stop offset="0.55" stop-color="#0F2027"/><stop offset="1" stop-color="#133A4A"/>
  </linearGradient>
  <radialGradient id="halo" cx="0.78" cy="0.5" r="0.45">
    <stop offset="0" stop-color="#2E9CC0" stop-opacity="0.22"/><stop offset="1" stop-color="#2E9CC0" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="lossfade" x1="0" x2="1">
    <stop offset="0" stop-color="#F0883E"/><stop offset="1" stop-color="#7FD1F0"/>
  </linearGradient>
  <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
    <feGaussianBlur stdDeviation="2.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
    <circle cx="1" cy="1" r="1" fill="#30363D" fill-opacity="0.55"/>
  </pattern>
</defs>
<style>
  .name {{ font: 700 38px "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; fill: #E6EDF3; }}
  .mono {{ font-family: "JetBrains Mono", "Cascadia Code", Consolas, ui-monospace, monospace; }}
  .handle {{ font-size: 22px; fill: #7FD1F0; }}
  .role {{ font-size: 15px; fill: #8B949E; }}
  .axis {{ font-size: 11px; fill: #6E7681; }}
  .edges line {{ stroke: #2E9CC0; stroke-width: 1; }}
  .node {{ fill: #0D1117; stroke: #7FD1F0; stroke-width: 2; animation: beat 3s ease-in-out infinite; }}
  @keyframes beat {{ 0%, 100% {{ fill: #0D1117; }} 50% {{ fill: #1B6A80; }} }}
  .fade {{ opacity: 0; animation: in .9s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
  .loss {{ fill: none; stroke: url(#lossfade); stroke-width: 2.2; stroke-linecap: round;
          stroke-dasharray: 900; stroke-dashoffset: 900; animation: draw 6s ease-out infinite; }}
  @keyframes draw {{ 0% {{ stroke-dashoffset: 900; }} 60%, 85% {{ stroke-dashoffset: 0; opacity: 1; }} 100% {{ stroke-dashoffset: 0; opacity: 0; }} }}
  .caret {{ animation: blink 1s steps(1) infinite; }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
</style>
<rect width="{W}" height="{H}" rx="14" fill="url(#bg)"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#dots)"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#halo)"/>
<g class="edges">{edges}</g>
{pulses}
{nodes}
<g class="fade">
  <text class="mono handle" x="70" y="92">&gt; {profile["login"]}<tspan class="caret">_</tspan></text>
  <text class="name" x="70" y="150">{profile["name"]}</text>
  <text class="mono role" x="72" y="184">{profile["role"]}</text>
</g>
<g class="fade" style="animation-delay:.4s">
  <line x1="70" y1="292" x2="560" y2="292" stroke="#30363D"/>
  <line x1="70" y1="292" x2="70" y2="232" stroke="#30363D"/>
  <text class="mono axis" x="78" y="230">loss</text>
  <text class="mono axis" x="512" y="308">epochs</text>
  <path class="loss" d="{loss}"/>
</g>
</svg>
'''


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(), encoding="utf-8")
    print(OUT)
