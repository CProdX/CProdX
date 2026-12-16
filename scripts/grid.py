from datetime import date

COLORS = ["#161B22", "#123B4A", "#1B6A80", "#2E9CC0", "#7FD1F0"]
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
          "juil.", "août", "sept.", "oct.", "nov.", "déc."]
CELL, GAP, LEFT, TOP = 11, 3, 34, 48


def level(count, top):
    if count == 0:
        return 0
    return min(4, 1 + int(3 * count / max(top, 1)))


def render(weeks, title):
    top = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0)
    width = max(LEFT + len(weeks) * (CELL + GAP) + 10, 408)
    height = TOP + 7 * (CELL + GAP) + 26
    cells, labels, last_month = [], [], None

    for x, week in enumerate(weeks):
        first = date.fromisoformat(week["contributionDays"][0]["date"])
        if first.month != last_month and first.day <= 7:
            labels.append(f'<text x="{LEFT + x * (CELL + GAP)}" y="{TOP - 8}">{MONTHS[first.month - 1]}</text>')
            last_month = first.month
        for d in week["contributionDays"]:
            lv = level(d["contributionCount"], top)
            cx = LEFT + x * (CELL + GAP)
            cy = TOP + d["weekday"] * (CELL + GAP)
            delay = x * 0.025 + d["weekday"] * 0.01
            glow = ' filter="url(#glow)"' if lv >= 3 else ""
            cells.append(
                f'<rect class="c" x="{cx}" y="{cy}" width="{CELL}" height="{CELL}" rx="2.5" '
                f'fill="{COLORS[lv]}" style="animation-delay:{delay:.3f}s"{glow}>'
                f'<title>{d["date"]} : {d["contributionCount"]}</title></rect>'
            )

    days = "".join(f'<text x="4" y="{TOP + i * (CELL + GAP) + 9}">{n}</text>'
                   for i, n in ((1, "lun."), (3, "mer."), (5, "ven.")))
    sweep_end = width + 120
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="1.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <linearGradient id="sweep" x1="0" x2="1">
    <stop offset="0" stop-color="#7FD1F0" stop-opacity="0"/>
    <stop offset="0.5" stop-color="#7FD1F0" stop-opacity="0.18"/>
    <stop offset="1" stop-color="#7FD1F0" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="grid"><rect x="{LEFT}" y="{TOP}" width="{width - LEFT - 10}" height="{7 * (CELL + GAP)}"/></clipPath>
</defs>
<style>
  text {{ font: 10px -apple-system, Segoe UI, Helvetica, Arial, sans-serif; fill: #7D8590; }}
  .total {{ font-size: 12px; fill: #C9D1D9; }}
  .c {{ opacity: 0; transform-box: fill-box; transform-origin: center; animation: pop .5s ease-out forwards; }}
  @keyframes pop {{ 0% {{ opacity: 0; transform: scale(.2); }} 70% {{ opacity: 1; transform: scale(1.15); }} 100% {{ opacity: 1; transform: scale(1); }} }}
  .sweep {{ animation: sweep 7s ease-in-out 2s infinite; }}
  @keyframes sweep {{ from {{ transform: translateX(-120px); }} to {{ transform: translateX({sweep_end}px); }} }}
</style>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="10" fill="#0D1117" stroke="#30363D"/>
<text class="total" x="{LEFT}" y="24">{title}</text>
{"".join(labels)}{days}
{"".join(cells)}
<g clip-path="url(#grid)"><rect class="sweep" x="0" y="{TOP}" width="120" height="{7 * (CELL + GAP)}" fill="url(#sweep)"/></g>
</svg>'''

