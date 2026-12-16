import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
README = ROOT / "README.md"

TAGS = {
    "Python": ("3776AB", "python", "white"), "Optuna": ("2F6EBA", None, "white"),
    "Hugging Face": ("FFD21E", "huggingface", "black"), "GGUF": ("30363D", None, "white"),
    "PHP": ("777BB4", "php", "white"), "HTML5": ("E34F26", "html5", "white"), "CSS3": ("1572B6", "css3", "white"),
    "C": ("A8B9CC", "c", "black"), "SDL2": ("1A3A5A", None, "white"), "CMake": ("064F8C", "cmake", "white"),
    "Java": ("ED8B00", "openjdk", "white"),
}


def badge(tag):
    color, logo, fg = TAGS.get(tag, ("30363D", None, "white"))
    url = f"https://img.shields.io/badge/{quote(tag.replace('-', '--'))}-{color}?style=flat-square"
    if logo:
        url += f"&logo={logo}&logoColor={fg}"
    return f'<img src="{url}" alt="{tag}"/>'


def is_public(repo):
    try:
        urllib.request.urlopen(f"https://api.github.com/repos/{PROFILE['login']}/{repo}", timeout=10)
        return True
    except urllib.error.HTTPError:
        return False


def live(repo):
    if not is_public(repo):
        return '<img src="https://img.shields.io/badge/d%C3%A9p%C3%B4t-priv%C3%A9-30363D?style=flat-square&labelColor=0D1117" alt="Dépôt privé"/>'
    return (f'<img src="https://raw.githubusercontent.com/{PROFILE["login"]}/{PROFILE["login"]}/output/badges/{repo}.svg" '
            f'alt="Dernière mise à jour et nombre de commits"/>')


def card(p):
    url = f"https://github.com/{PROFILE['login']}/{p['repo']}"
    text = " ".join(p["lines"])
    return (f'<td width="50%" valign="top">\n\n'
            f'<h3><a href="{url}">{p["repo"]}</a></h3>\n'
            f'<b>{p["title"]}</b><br/>\n<sub>{text}</sub>\n\n'
            f'<p>{" ".join(badge(t) for t in p["tags"])}</p>\n'
            f'<p>{live(p["repo"])}</p>\n\n</td>')


def projects():
    ps = PROFILE["projects"]
    rows = []
    for i in range(0, len(ps), 2):
        cells = "\n".join(card(p) for p in ps[i:i + 2])
        rows.append(f"<tr>\n{cells}\n</tr>")
    return "<table>\n" + "\n".join(rows) + "\n</table>"


if __name__ == "__main__":
    text = README.read_text(encoding="utf-8")
    new = re.sub(r"(<!-- projets:debut -->).*?(<!-- projets:fin -->)",
                 lambda m: f"{m.group(1)}\n{projects()}\n{m.group(2)}", text, flags=re.S)
    README.write_text(new, encoding="utf-8")
    print("modifié" if new != text else "inchangé")
