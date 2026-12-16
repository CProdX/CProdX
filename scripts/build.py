import json
import os
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grid  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
NOW = datetime.now(timezone.utc)
BLOCKED = [w.strip().lower() for w in os.environ.get("BLOCKED_WORDS", "").split(",") if w.strip()]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(first: 60, ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name isPrivate isFork pushedAt stargazerCount
        primaryLanguage { name }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
        defaultBranchRef { target { ... on Commit {
          history(first: 6) { totalCount nodes { messageHeadline committedDate } }
        } } }
      }
    }
  }
}
"""

NOISE = {"Makefile", "CMake", "Batchfile", "Dockerfile", "Procfile"}
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": PROFILE["login"]}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req) as r:
        return json.load(r)["data"]["user"]


def cut(text, n):
    return text if len(text) <= n else text[: n - 1] + "…"


def clean(text):
    low = text.lower()
    return not any(word in low for word in BLOCKED)


def ago(iso):
    delta = NOW - datetime.fromisoformat(iso.replace("Z", "+00:00"))
    s = int(delta.total_seconds())
    if s < 3600:
        return f"il y a {max(s // 60, 1)} min"
    if s < 86400:
        return f"il y a {s // 3600} h"
    if s < 86400 * 45:
        return f"il y a {s // 86400} j"
    return f"il y a {s // (86400 * 30)} mois"


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    for i, c in enumerate(reversed(counts)):
        if c:
            current += 1
        elif i:
            break
    return current, longest


def collect(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    repos = {r["name"]: r for r in user["repositories"]["nodes"]}
    current, longest = streaks(days)
    by_day = [0] * 7
    for d in days:
        by_day[(date.fromisoformat(d["date"]).weekday())] += d["contributionCount"]

    projects, commits = [], []
    for p in PROFILE["projects"]:
        r = repos.get(p["repo"]) or {}
        hist = ((r.get("defaultBranchRef") or {}).get("target") or {}).get("history") or {}
        projects.append({
            **p,
            "public": bool(r) and not r.get("isPrivate"),
            "pushed": r.get("pushedAt"),
            "language": p.get("lang") or (r.get("primaryLanguage") or {}).get("name"),
            "stars": r.get("stargazerCount", 0),
            "commits": hist.get("totalCount", 0),
        })
        if r and not r.get("isPrivate"):
            for c in hist.get("nodes", []):
                if clean(c["messageHeadline"]):
                    commits.append({"repo": p["repo"], "msg": c["messageHeadline"], "date": c["committedDate"]})
    commits.sort(key=lambda c: c["date"], reverse=True)

    sizes, colors = {}, {}
    for r in user["repositories"]["nodes"]:
        if r["isFork"]:
            continue
        for e in r["languages"]["edges"]:
            name = e["node"]["name"]
            if name not in NOISE:
                sizes[name] = sizes.get(name, 0) + e["size"]
                colors[name] = e["node"]["color"] or "#8B949E"
    total_size = sum(sizes.values()) or 1
    langs = [{"name": n, "pct": 100 * v / total_size, "color": colors[n]}
             for n, v in sorted(sizes.items(), key=lambda kv: -kv[1])[:6]]

    return {
        "name": PROFILE["name"],
        "role": PROFILE["role"],
        "updated": NOW.isoformat(timespec="minutes"),
        "total": cal["totalContributions"],
        "commit_total": user["contributionsCollection"]["totalCommitContributions"],
        "langs": langs,
        "weeks": cal["weeks"],
        "streak": current,
        "longest": longest,
        "best_day": DAYS[max(range(7), key=by_day.__getitem__)] if any(by_day) else None,
        "active_days": sum(1 for d in days if d["contributionCount"]),
        "projects": projects,
        "commits": commits[:8],
    }


LH, X0, Y0 = 22, 24, 66
COL = {"p": "#7EE787", "d": "#79C0FF", "t": "#C9D1D9", "m": "#8B949E", "a": "#7FD1F0", "o": "#F0883E", "y": "#E3B341"}


class Terminal:
    def __init__(self, width=408, font=13, rows=13):
        self.scenes, self.css, self.t = [], [], 0.0
        self.n = 0
        self.w, self.fs, self.cw, self.rows = width, font, font * 0.6, rows

    def scene(self, steps, hold=3.2):
        start = self.t
        items, row, t = [], 0, start + 0.4
        for kind, payload in steps:
            if kind == "cmd":
                items.append(("cmd", row, t, payload))
                t += 0.35 + len(payload) * 0.055 + 0.25
                row += 1
            else:
                for line in payload:
                    items.append(("out", row, t, line))
                    t += 0.07
                    row += 1
                t += 0.35
        self.t = t + hold
        self.scenes.append((start, self.t, items))

    def kf(self, name, body):
        self.css.append(f"@keyframes {name} {{ {body} }} .{name} {{ animation: {name} {{T}}s linear infinite; }}")

    def vis(self, s, e):
        self.n += 1
        name = f"v{self.n}"
        self.kf(name, self._vis_body(s, e))
        return name

    def _vis_body(self, s, e):
        return f"__VIS__{s:.3f}__{e:.3f}__"

    def render(self, title):
        T, W, CW, FS = self.t, self.w, self.cw, self.fs
        pct = lambda x: f"{100 * x / T:.3f}%"
        out = []
        for start, end, items in self.scenes:
            for kind, row, s, payload in items:
                y = Y0 + row * LH
                cls = self.vis(s, end)
                if kind == "out":
                    out.append(f'<text class="{cls}" x="{X0}" y="{y}">{self.spans(payload)}</text>')
                    continue
                n = len(payload)
                width = n * CW
                typed = s + 0.35 + n * 0.055
                self.n += 1
                mv, cur = f"m{self.n}", f"c{self.n}"
                self.css.append(
                    f"@keyframes {mv} {{ 0%, {pct(s + 0.35)} {{ transform: translateX(0px); animation-timing-function: steps({n}, end); }} "
                    f"{pct(typed)}, 100% {{ transform: translateX({width:.1f}px); }} }} "
                    f".{mv} {{ animation: {mv} {T:.2f}s linear infinite; }}")
                self.kf(cur, self._vis_body(s, typed + 0.25))
                cx = X0 + 2 * CW
                out.append(
                    f'<g class="{cls}"><text x="{X0}" y="{y}"><tspan fill="{COL["p"]}">$</tspan></text>'
                    f'<text x="{cx}" y="{y}" textLength="{width:.1f}" lengthAdjust="spacingAndGlyphs">{escape(payload)}</text>'
                    f'<g class="{mv}"><rect x="{cx}" y="{y - 15}" width="{W}" height="{LH}" fill="#0D1117"/>'
                    f'<rect class="{cur}" x="{cx}" y="{y - 14}" width="{CW:.1f}" height="18" fill="{COL["a"]}"/></g></g>')
        css = "\n".join(self.css).replace("{T}", f"{T:.2f}")
        css = self._expand(css, T)
        height = Y0 + self.rows * LH - 6
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}">
<style>
  text {{ font: {FS}px "JetBrains Mono", "Cascadia Code", Consolas, ui-monospace, monospace; fill: {COL["t"]}; white-space: pre; }}
  .title {{ font-size: 12px; fill: #8B949E; }}
{css}
</style>
<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="10" fill="#0D1117" stroke="#30363D"/>
<path d="M0.5 10.5 a10 10 0 0 1 10 -10 h{W - 21} a10 10 0 0 1 10 10 v25 h-{W - 1} z" fill="#161B22"/>
<line x1="0" y1="36" x2="{W}" y2="36" stroke="#30363D"/>
<circle cx="20" cy="18" r="6" fill="#FF5F57"/><circle cx="40" cy="18" r="6" fill="#FEBC2E"/><circle cx="60" cy="18" r="6" fill="#28C840"/>
<text class="title" x="{W / 2}" y="22" text-anchor="middle">{escape(title)}</text>
{"".join(out)}
</svg>
'''

    @staticmethod
    def _expand(css, T):
        import re

        def repl(m):
            s, e = float(m.group(1)), float(m.group(2))
            a, b = 100 * s / T, 100 * e / T
            return (f"0%, {max(a - 0.01, 0):.3f}% {{ opacity: 0; }} {a:.3f}%, {b:.3f}% {{ opacity: 1; }} "
                    f"{min(b + 0.01, 100):.3f}%, 100% {{ opacity: 0; }}")
        return re.sub(r"__VIS__([\d.]+)__([\d.]+)__", repl, css)

    @staticmethod
    def spans(parts):
        if isinstance(parts, str):
            parts = [("t", parts)]
        return "".join(f'<tspan fill="{COL[c]}">{escape(txt)}</tspan>' for c, txt in parts)


def terminal(data):
    term = Terminal()
    ls_rows = [[("d", f"{cut(p['repo'], 25) + '/':<27}"),
                ("y" if p["pushed"] else "m", ago(p["pushed"]) if p["pushed"] else "privé")]
               for p in sorted(data["projects"], key=lambda p: p["pushed"] or "", reverse=True)]
    term.scene([
        ("cmd", "whoami"),
        ("out", [[("a", PROFILE["name"])], [("m", PROFILE["role"])]]),
        ("cmd", "ls -t ~/projets"),
        ("out", ls_rows),
    ])
    term.scene([
        ("cmd", "git log --oneline -8"),
        ("out", [[("o", f"{cut(c['repo'], 10):<12}"), ("t", f"{cut(c['msg'], 20):<22}"), ("m", ago(c["date"]))]
                 for c in data["commits"][:8]] or [[("m", "aucun commit public récent")]]),
    ])
    term.scene([
        ("cmd", "./train --demo"),
        ("out", [[("y", f"epoch {e:>2}  "), ("t", f"loss {l:.3f}  "), ("p", "█" * k + "░" * (12 - k))]
                 for e, l, k in ((1, 2.214, 2), (2, 1.187, 5), (4, 0.512, 8), (8, 0.143, 11), (12, 0.041, 12))]),
        ("cmd", "./explorer"),
        ("out", [[("p", "terminal interactif prêt")], [("d", PROFILE["site"].replace("https://", ""))],
                 [("m", "clique sur la fenêtre pour y entrer")]]),
    ], hold=4.5)
    return term.render(f"cprodx@github  ·  maj {NOW.strftime('%d/%m %H:%M')} UTC")


def stats_card(data):
    w, h = 408, 346
    items = [("contributions", data["total"]), ("commits", data["commit_total"]),
             ("jours actifs", data["active_days"]), ("série en cours", f"{data['streak']} j"),
             ("record", f"{data['longest']} j"), ("jour favori", data["best_day"] or "·")]
    cells = []
    for i, (label, value) in enumerate(items):
        x, y = 24 + (i % 3) * 130, 88 + (i // 3) * 66
        cells.append(f'<g class="up" style="animation-delay:{0.1 * i:.1f}s">'
                     f'<text class="big" x="{x}" y="{y}">{escape(str(value))}</text>'
                     f'<text class="lab" x="{x}" y="{y + 20}">{label}</text></g>')
    bar, legend, x = [], [], 0.0
    bx, bw, by = 24, w - 48, 236
    for i, l in enumerate(data["langs"]):
        seg = bw * l["pct"] / 100
        bar.append(f'<rect x="{bx + x:.1f}" y="{by}" width="{seg:.1f}" height="10" fill="{l["color"]}"/>')
        x += seg
        lx, ly = bx + (i % 2) * 186, by + 40 + (i // 2) * 24
        legend.append(f'<g class="up" style="animation-delay:{0.3 + 0.08 * i:.2f}s">'
                      f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{l["color"]}"/>'
                      f'<text class="lg" x="{lx + 16}" y="{ly}">{escape(l["name"])}</text>'
                      f'<text class="pc" x="{lx + 168}" y="{ly}" text-anchor="end">{l["pct"]:.1f} %</text></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs><clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5"/></clipPath></defs>
<style>
  text {{ font-family: "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; }}
  .h {{ font-size: 15px; font-weight: 600; fill: #7FD1F0; }}
  .big {{ font-size: 26px; font-weight: 700; fill: #E6EDF3; }}
  .lab, .pc {{ font-size: 12px; fill: #8B949E; }}
  .lg {{ font-size: 13px; fill: #C9D1D9; }}
  .up {{ opacity: 0; animation: up .6s ease-out forwards; }}
  @keyframes up {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  .grow {{ transform-origin: {bx}px {by + 5}px; animation: grow 1.4s cubic-bezier(.2,.8,.2,1) forwards; transform: scaleX(0); }}
  @keyframes grow {{ to {{ transform: scaleX(1); }} }}
</style>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="#0D1117" stroke="#30363D"/>
<text class="h" x="24" y="40">Les 12 derniers mois</text>
<line x1="24" y1="182" x2="{w - 24}" y2="182" stroke="#21262D"/>
<text class="h" x="24" y="{by - 18}">Langages</text>
{"".join(cells)}
<g clip-path="url(#bar)"><g class="grow">{"".join(bar)}</g></g>
{"".join(legend)}
</svg>
'''


TAG_COLORS = {
    "Python": "#3776AB", "Optuna": "#2F6EBA", "Hugging Face": "#C9A400", "GGUF": "#484F58",
    "PHP": "#777BB4", "HTML5": "#E34F26", "CSS3": "#1572B6", "C": "#5C6B7A", "SDL2": "#1A5A8A",
    "CMake": "#064F8C", "Java": "#ED8B00", "scikit-learn": "#F7931E", "pandas": "#6A5ACD",
    "Jupyter": "#F37626", "JavaScript": "#D4B830", "Rust": "#CE422B", "Tesseract": "#3D7EBB",
    "React": "#61DAFB", "TypeScript": "#3178C6", "PWA": "#7A3FE0", "Laravel": "#FF2D20",
}
LANG_COLORS = {"Python": "#3572A5", "C": "#555555", "Java": "#B07219", "PHP": "#4F5D95",
               "JavaScript": "#F1E05A", "TypeScript": "#3178C6"}


def project_card(p, delay):
    w, h = 408, 196
    tags, x = [], 24
    for t in p["tags"]:
        tw = 14 + len(t) * 6.6
        tags.append(f'<rect x="{x:.0f}" y="122" width="{tw:.0f}" height="20" rx="10" fill="{TAG_COLORS.get(t, "#484F58")}" fill-opacity=".22" '
                    f'stroke="{TAG_COLORS.get(t, "#484F58")}"/><text class="tag" x="{x + tw / 2:.0f}" y="136" text-anchor="middle">{escape(t)}</text>')
        x += tw + 6
    lang = p.get("language") or ""
    if p["public"] and p["pushed"]:
        foot = (f'<circle cx="30" cy="172" r="5" fill="{LANG_COLORS.get(lang, "#7FD1F0")}"/>'
                f'<text class="ft" x="41" y="176">{escape(lang)}</text>'
                f'<text class="ft" x="{w - 24}" y="176" text-anchor="end">{p["commits"]} commits · maj {ago(p["pushed"])}</text>')
    else:
        foot = (f'<circle cx="30" cy="172" r="5" fill="{LANG_COLORS.get(lang, "#7FD1F0")}"/>'
                f'<text class="ft" x="41" y="176">{escape(lang)}</text>'
                f'<text class="ft" x="{w - 24}" y="176" text-anchor="end">dépôt privé · à explorer dans le terminal</text>')
    lines = "".join(f'<text class="ln" x="24" y="{88 + i * 18}">{escape(l)}</text>' for i, l in enumerate(p["lines"][:2]))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>
  <linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="#7FD1F0" stop-opacity="0"/><stop offset=".5" stop-color="#7FD1F0"/><stop offset="1" stop-color="#7FD1F0" stop-opacity="0"/></linearGradient>
  <clipPath id="r"><rect width="{w}" height="{h}" rx="10"/></clipPath>
</defs>
<style>
  text {{ font-family: "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; }}
  .repo {{ font-size: 17px; font-weight: 600; fill: #7FD1F0; }}
  .ti {{ font-size: 14px; font-weight: 600; fill: #E6EDF3; }}
  .ln {{ font-size: 12.5px; fill: #8B949E; }}
  .tag {{ font-size: 11px; fill: #E6EDF3; }}
  .ft {{ font-size: 12px; fill: #8B949E; }}
  .in {{ opacity: 0; animation: in .7s ease-out {delay:.2f}s forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  .sweep {{ animation: sweep 6s ease-in-out {delay + 1:.2f}s infinite; transform: translateX(-200px); }}
  @keyframes sweep {{ 0% {{ transform: translateX(-200px); }} 50%, 100% {{ transform: translateX({w}px); }} }}
</style>
<g clip-path="url(#r)">
<rect width="{w}" height="{h}" fill="#0D1117"/>
<rect class="sweep" width="200" height="2" fill="url(#edge)"/>
</g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="none" stroke="#30363D"/>
<g class="in">
<path transform="translate(24 21)" fill="#8B949E" d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.25.25 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/>
<text class="repo" x="46" y="34">{escape(p["repo"])}</text>
<text class="ti" x="24" y="62">{escape(p["title"])}</text>
{lines}
{"".join(tags)}
<line x1="24" y1="154" x2="{w - 24}" y2="154" stroke="#21262D"/>
{foot}
</g>
</svg>
'''


def badge(text_left, text_right):
    cw = 6.0
    lw, rw = 12 + len(text_left) * cw, 12 + len(text_right) * cw
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{lw + rw:.0f}" height="20">'
            f'<rect width="{lw:.0f}" height="20" fill="#0D1117"/><rect x="{lw:.0f}" width="{rw:.0f}" height="20" fill="#1B6A80"/>'
            f'<g font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" fill="#E6EDF3">'
            f'<text x="6" y="14">{escape(text_left)}</text><text x="{lw + 6:.0f}" y="14">{escape(text_right)}</text></g></svg>')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = collect(fetch())
    weeks = data["weeks"][-52:]
    older, recent = weeks[:26], weeks[26:]
    count = lambda ws: sum(d["contributionCount"] for w in ws for d in w["contributionDays"])
    (OUT / "grid-1.svg").write_text(grid.render(older, f"{data['total']} contributions sur 12 mois"), encoding="utf-8")
    (OUT / "grid-2.svg").write_text(grid.render(recent, f"dont {count(recent)} ces 6 derniers mois"), encoding="utf-8")
    (OUT / "terminal.svg").write_text(terminal(data), encoding="utf-8")
    (OUT / "stats.svg").write_text(stats_card(data), encoding="utf-8")
    (OUT / "cards").mkdir(exist_ok=True)
    for i, p in enumerate(q for q in data["projects"] if q.get("card", True)):
        (OUT / "cards" / f"{p['repo']}.svg").write_text(project_card(p, 0.12 * i), encoding="utf-8")
    (OUT / "badges").mkdir(exist_ok=True)
    for p in data["projects"]:
        if p["pushed"]:
            right = f"{ago(p['pushed'])} · {p['commits']} commits"
            (OUT / "badges" / f"{p['repo']}.svg").write_text(badge("mis à jour", right), encoding="utf-8")
    public = {k: v for k, v in data.items() if k != "weeks"}
    (OUT / "data.json").write_text(json.dumps(public, ensure_ascii=False, indent=1), encoding="utf-8")
    print(OUT, data["total"], len(data["commits"]))
