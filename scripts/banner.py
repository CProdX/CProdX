import hashlib
import json
import random
import re
import sys
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "banner.svg"
W, H = 1200, 320
LAYERS = [5, 7, 7, 5, 3]
NET_X0, NET_X1, NET_Y0, NET_Y1 = 600, 940, 20, 300
BAR_X, BAR_Y, BAR_W, BAR_GAP, BAR_MAX = 985, 250, 9, 4, 180
CYCLE = 5


def link(a, b):
    mid = (a[0] + b[0]) / 2
    return f"M{a[0]:.1f},{a[1]:.1f}C{mid:.1f},{a[1]:.1f} {mid:.1f},{b[1]:.1f} {b[0]:.1f},{b[1]:.1f}"


def network(rng):
    layers = []
    for i, n in enumerate(LAYERS):
        x = NET_X0 + i * (NET_X1 - NET_X0) / (len(LAYERS) - 1)
        step = (NET_Y1 - NET_Y0) / (max(LAYERS) + 1)
        top = (NET_Y0 + NET_Y1) / 2 - step * (n - 1) / 2
        layers.append([(x, top + step * j) for j in range(n)])

    edges = "".join(f'<path d="{link(a, b)}" stroke-opacity="{0.06 + 0.34 * rng.random() ** 2:.2f}"/>'
                    for left, right in zip(layers, layers[1:]) for a in left for b in right)

    pulses = []
    for _ in range(18):
        path = [rng.choice(layer) for layer in layers]
        path.append((BAR_X - 8, 160))
        d = "".join(link(a, b) if i == 0 else link(a, b)[link(a, b).index("C"):]
                    for i, (a, b) in enumerate(zip(path, path[1:])))
        timing = f'dur="{CYCLE}s" begin="{rng.random() * CYCLE:.2f}s" repeatCount="indefinite"'
        pulses.append(f'<circle r="2.6" opacity="0"><animateMotion path="{d}" {timing}/>'
                      f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.1;0.85;1" {timing}/></circle>')

    nodes = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" style="animation-delay:{i * 0.6 + j * 0.06:.2f}s"/>'
                    for i, layer in enumerate(layers) for j, (x, y) in enumerate(layer))
    return edges, "".join(pulses), nodes


def losses(pd=0.02, rho=0.15, bins=13, width=0.005):
    """Histogramme du taux de défaut annuel dans le modèle de Vasicek."""
    n = NormalDist()

    def cdf(x):
        return n.cdf(((1 - rho) ** 0.5 * n.inv_cdf(x) - n.inv_cdf(pd)) / rho ** 0.5) if x else 0

    share = [cdf((i + 1) * width) - cdf(i * width) for i in range(bins)]
    bars = []
    for i, s in enumerate(share):
        h = max(BAR_MAX * s / max(share), 5)
        tail = ' class="tail"' if cdf(i * width) > 0.9 else ""
        bars.append(f'<rect{tail} x="{BAR_X + i * (BAR_W + BAR_GAP)}" y="{BAR_Y - h:.1f}" width="{BAR_W}" '
                    f'height="{h:.1f}" rx="2" style="animation-delay:{0.5 + i * 0.07:.2f}s"/>')
    return "".join(bars)


def render():
    profile = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
    edges, pulses, nodes = network(random.Random(7))
    words = profile["name"].split()
    first, second = " ".join(words[:2]), " ".join(words[2:])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="0.6">
    <stop offset="0" stop-color="#0D1117"/><stop offset="0.5" stop-color="#0E1A24"/><stop offset="1" stop-color="#12303F"/>
  </linearGradient>
  <radialGradient id="halo" cx="0.66" cy="0.5" r="0.4">
    <stop offset="0" stop-color="#2E9CC0" stop-opacity="0.24"/><stop offset="1" stop-color="#2E9CC0" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="bar" x1="0" y1="{BAR_Y - BAR_MAX}" x2="0" y2="{BAR_Y}" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#7FD1F0"/><stop offset="1" stop-color="#2E7FA0"/>
  </linearGradient>
</defs>
<style>
  .mono {{ font-family: "JetBrains Mono", "Cascadia Code", Consolas, ui-monospace, monospace; }}
  .handle {{ font-size: 22px; fill: #7FD1F0; }}
  .name {{ font: 700 56px "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; fill: #F0F6FC; letter-spacing: -1px; }}
  .role {{ font-size: 18px; fill: #A3B1C2; }}
  .edges path {{ fill: none; stroke: #4FB3D4; }}
  .pulses circle {{ fill: #B8E8FA; }}
  .nodes circle {{ fill: #0E1A24; stroke: #7FD1F0; stroke-width: 2; animation: fire {CYCLE}s ease-in-out infinite; }}
  @keyframes fire {{ 0%, 30%, 100% {{ fill: #0E1A24; }} 12% {{ fill: #7FD1F0; }} }}
  .bars rect {{ fill: url(#bar); transform-origin: 0 {BAR_Y}px; animation: grow .9s cubic-bezier(.2,.8,.2,1) backwards; }}
  .bars .tail {{ fill: #F0883E; }}
  @keyframes grow {{ from {{ transform: scaleY(0); }} }}
  .caret {{ animation: blink 1.1s steps(1) infinite; }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .pulses {{ display: none; }} }}
</style>
<rect width="{W}" height="{H}" rx="14" fill="url(#bg)"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#halo)"/>
<g class="edges">{edges}</g>
<g class="pulses">{pulses}</g>
<g class="nodes">{nodes}</g>
<g class="bars">{losses()}</g>
<text class="mono handle" x="64" y="82">&gt; {profile["login"]}<tspan class="caret">_</tspan></text>
<text class="name" x="62" y="150">{first}</text>
<text class="name" x="62" y="212">{second}</text>
<text class="mono role" x="64" y="256">{profile["role"]}</text>
</svg>
'''


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    svg = render()
    OUT.write_text(svg, encoding="utf-8")
    if len(sys.argv) == 1:
        # Une adresse différente par version évite que les navigateurs gardent l'ancienne image.
        version = hashlib.sha256(svg.encode()).hexdigest()[:8]
        readme = ROOT / "README.md"
        text = readme.read_text(encoding="utf-8")
        readme.write_text(re.sub(r"assets/banner\.svg(\?v=\w+)?", f"assets/banner.svg?v={version}", text), encoding="utf-8")
    print(OUT)
