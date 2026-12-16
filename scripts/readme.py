import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
README = ROOT / "README.md"
RAW = f"https://raw.githubusercontent.com/{PROFILE['login']}/{PROFILE['login']}/output/cards"


def is_public(repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{PROFILE['login']}/{repo}")
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"bearer {os.environ['GITHUB_TOKEN']}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return not json.load(r)["private"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise


def card(p):
    url = (f"https://github.com/{PROFILE['login']}/{p['repo']}" if is_public(p["repo"])
           else f"{PROFILE['site']}#{p['repo']}")
    alt = f"{p['repo']} : {p['title']}"
    return f'<a href="{url}"><img src="{RAW}/{p["repo"]}.svg" alt="{alt}"/></a>'


def projects():
    ps = [p for p in PROFILE["projects"] if p.get("card", True)]
    rows = [" ".join(card(p) for p in ps[i:i + 2]) for i in range(0, len(ps), 2)]
    return "\n".join(f'<p align="center">\n  {row}\n</p>' for row in rows)


if __name__ == "__main__":
    text = README.read_text(encoding="utf-8")
    new = re.sub(r"(<!-- projets:debut -->).*?(<!-- projets:fin -->)",
                 lambda m: f"{m.group(1)}\n{projects()}\n{m.group(2)}", text, flags=re.S)
    README.write_text(new, encoding="utf-8")
    print("modifié" if new != text else "inchangé")
