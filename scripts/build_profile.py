#!/usr/bin/env python3
"""
Builds the dynamic parts of the profile:
  * assets/stats.svg      - animated stats card (drawn from scratch, no 3rd-party service)
  * README.md             - refreshes the "Latest projects" table between the REPOS markers
Runs inside GitHub Actions (stdlib only, no pip install needed).
"""
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "MIR-RIAZUL")
TOKEN = os.environ.get("GITHUB_TOKEN")
ROOT = Path(__file__).resolve().parent.parent

LANG_COLORS = {
    "Dart": "#00B4AB", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "PHP": "#8892BF", "HTML": "#e34c26", "CSS": "#8957e5", "Java": "#e8a13a",
    "Python": "#3572A5", "C": "#9aa0a6", "C++": "#f34b7d", "Kotlin": "#A97BFF",
    "Swift": "#F05138", "Go": "#00ADD8", "Shell": "#89e051",
}
DEFAULT_COLOR = "#8b949e"


def api(path):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-builder",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_repos():
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&page={page}&type=owner&sort=updated")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def fmt(n):
    return f"{n/1000:.1f}k" if n >= 1000 else str(n)


def build_svg(profile, repos):
    own = [r for r in repos if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in own)
    langs = Counter(r["language"] for r in own if r["language"])
    total = sum(langs.values()) or 1
    top = langs.most_common(6)

    tiles = [
        ("Repositories", profile["public_repos"]),
        ("Stars earned", stars),
        ("Followers", profile["followers"]),
        ("Following", profile["following"]),
    ]

    W, H = 800, 330
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub overview for {escape(USER)}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#161b3a"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#58a6ff"/><stop offset="1" stop-color="#a371f7"/>
    </linearGradient>
    <clipPath id="barClip"><rect x="32" y="206" height="14" width="736" rx="7">
      <animate attributeName="width" from="0" to="736" dur="1.6s" begin="0.4s" fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1" keyTimes="0;1"/>
    </rect></clipPath>
  </defs>
  <style>
    text {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }}
    .title {{ font-size: 20px; font-weight: 700; fill: #e6edf3; }}
    .sub   {{ font-size: 12px; fill: #8b949e; }}
    .val   {{ font-size: 30px; font-weight: 800; fill: url(#accent); }}
    .lbl   {{ font-size: 12px; fill: #8b949e; letter-spacing: 1px; text-transform: uppercase; }}
    .leg   {{ font-size: 13px; fill: #c9d1d9; }}
    .pct   {{ font-size: 13px; fill: #8b949e; }}
    .tile  {{ animation: rise .7s ease-out both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: none; }} }}
  </style>
  <rect width="{W}" height="{H}" rx="16" fill="url(#bg)" stroke="#30363d"/>
  <text x="32" y="46" class="title">GitHub Overview</text>
  <text x="{W-32}" y="46" class="sub" text-anchor="end">@{escape(USER)}</text>
''']

    # stat tiles
    for i, (label, value) in enumerate(tiles):
        x = 32 + i * 188
        out.append(f'''  <g class="tile" style="animation-delay:{i*0.12:.2f}s">
    <rect x="{x}" y="68" width="172" height="92" rx="12" fill="#ffffff" fill-opacity="0.04" stroke="#ffffff" stroke-opacity="0.08"/>
    <text x="{x+18}" y="114" class="val">{fmt(value)}</text>
    <text x="{x+18}" y="140" class="lbl">{label}</text>
  </g>
''')

    # language bar
    out.append('  <text x="32" y="192" class="title" style="font-size:16px">Top languages</text>\n')
    out.append('  <g clip-path="url(#barClip)">\n    <rect x="32" y="206" width="736" height="14" rx="7" fill="#ffffff" fill-opacity="0.06"/>\n')
    x = 32.0
    for name, count in top:
        w = 736 * count / total
        color = LANG_COLORS.get(name, DEFAULT_COLOR)
        out.append(f'    <rect x="{x:.1f}" y="206" width="{w:.1f}" height="14" fill="{color}"/>\n')
        x += w
    out.append('  </g>\n')

    # legend (3 columns x 2 rows)
    for i, (name, count) in enumerate(top):
        col, row = i % 3, i // 3
        lx, ly = 32 + col * 250, 252 + row * 28
        color = LANG_COLORS.get(name, DEFAULT_COLOR)
        pct = 100 * count / total
        out.append(f'''  <g class="tile" style="animation-delay:{0.6+i*0.1:.2f}s">
    <circle cx="{lx+6}" cy="{ly-4}" r="6" fill="{color}"/>
    <text x="{lx+20}" y="{ly}" class="leg">{escape(name)}</text>
    <text x="{lx+200}" y="{ly}" class="pct" text-anchor="end">{pct:.1f}%</text>
  </g>
''')

    stamp = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    out.append(f'  <text x="{W-32}" y="{H-16}" class="sub" text-anchor="end">Auto-updated {stamp}</text>\n</svg>\n')

    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets" / "stats.svg").write_text("".join(out), encoding="utf-8")


def build_repo_table(repos):
    rows = [
        r for r in sorted(repos, key=lambda r: r["pushed_at"], reverse=True)
        if not r["fork"] and r["name"].lower() != USER.lower()
    ][:6]
    lines = ["| Project | What it is | Stack | ⭐ |", "| :-- | :-- | :-- | --: |"]
    for r in rows:
        desc = (r["description"] or "—").replace("|", "/").strip()
        lines.append(
            f"| [**{r['name']}**]({r['html_url']}) | {desc} | {r['language'] or '—'} | {r['stargazers_count']} |"
        )
    return "\n".join(lines)


def update_readme(block):
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!--REPOS:START-->)(.*?)(<!--REPOS:END-->)", re.S)
    if not pattern.search(text):
        print("README markers not found, skipping repo table")
        return
    path.write_text(pattern.sub(lambda m: f"{m.group(1)}\n{block}\n{m.group(3)}", text), encoding="utf-8")


def main():
    profile = api(f"/users/{USER}")
    repos = fetch_repos()
    build_svg(profile, repos)
    update_readme(build_repo_table(repos))
    print(f"Done: {len(repos)} repos processed for {USER}")


if __name__ == "__main__":
    main()
