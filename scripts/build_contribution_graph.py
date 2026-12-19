#!/usr/bin/env python3
"""Render GitHub telemetry SVGs in the Titanium Editorial & Signal Orange palette.

Outputs:
  1. contributions.svg — 365-day commit heatmap with total, active days, peak day, and streak
  2. languages.svg     — Live code-language share bar across owned public repositories
                         (excludes static markup & config files for an honest engineering breakdown)

Usage:
    python3 scripts/build_contribution_graph.py <github-username> <contributions.svg> [languages.svg]
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date

BG = "#101215"
HEADER_BG = "#15181D"
BORDER = "#2A2E35"
TEXT = "#F2EFE9"
MUTED = "#7D838D"
ACCENT = "#FF5C35"
EMPTY = "#1B1E24"
LEVELS = {
    "NONE": EMPTY,
    "FIRST_QUARTILE": "#4A2319",
    "SECOND_QUARTILE": "#8F351E",
    "THIRD_QUARTILE": "#D44A26",
    "FOURTH_QUARTILE": "#FF5C35",
}
FONT_MONO = "'SF Mono','Fira Code',Menlo,Consolas,monospace"

# Exclude static markup / config so the bar reflects programming languages honestly.
EXCLUDED_LANGS = {
    "HTML", "CSS", "SCSS", "Sass", "Less", "Dockerfile", "Mako", "Batchfile", "Shell", "Makefile", "Procfile"
}
LANG_COLORS = [
    "#FF5C35",  # 1st — Signal Vermilion
    "#F2EFE9",  # 2nd — Warm Bone
    "#8B919A",  # 3rd — Machined Titanium
    "#3FB950",  # 4th — Live Telemetry Green
    "#5A616C",  # 5th — Graphite
    "#353B45",  # 6th — Slate
]

CELL, GAP = 12, 4
PITCH = CELL + GAP
LEFT, TOP = 54, 78

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          firstDay
          contributionDays { date contributionCount contributionLevel weekday }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node { name }
          }
        }
      }
    }
  }
}
"""


def fetch(username: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Set GITHUB_TOKEN or GH_TOKEN to read GitHub telemetry.")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": username}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        sys.exit(f"GitHub API returned {exc.code}: {exc.read()[:200]!r}")
    if "errors" in payload:
        sys.exit(f"GraphQL error: {payload['errors']}")
    return payload["data"]["user"]


def compute_longest_streak(days: list[dict]) -> int:
    best = cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def build_contributions(cal: dict) -> tuple[str, int]:
    weeks = cal["weeks"]
    total = cal["totalContributions"]

    all_days = sorted((d for w in weeks for d in w["contributionDays"]), key=lambda x: x["date"])
    active_days = sum(1 for d in all_days if d["contributionCount"] > 0)
    peak_day = max((d["contributionCount"] for d in all_days), default=0)
    streak = compute_longest_streak(all_days)

    width = LEFT + len(weeks) * PITCH + 22
    height = TOP + 7 * PITCH + 46

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{total} contributions across {active_days} active days">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="42" rx="6" fill="{HEADER_BG}"/>',
        f'<rect x="0.5" y="26" width="{width - 1}" height="17" fill="{HEADER_BG}"/>',
        f'<line x1="0" y1="43" x2="{width}" y2="43" stroke="{BORDER}" stroke-width="1"/>',
        f'<rect x="20" y="17" width="8" height="8" fill="{ACCENT}"/>',
        f'<text x="36" y="25" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.2" fill="{TEXT}">COMMIT TELEMETRY // 365D</text>',
        f'<text x="{width - 22}" y="25" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT}">'
        f'<tspan fill="{ACCENT}" font-weight="700">{total}</tspan><tspan fill="{MUTED}"> TOTAL</tspan>'
        f'<tspan fill="{BORDER}">  |  </tspan>'
        f'<tspan fill="{TEXT}" font-weight="700">{active_days}</tspan><tspan fill="{MUTED}"> ACTIVE</tspan>'
        f'<tspan fill="{BORDER}">  |  </tspan>'
        f'<tspan fill="{TEXT}" font-weight="700">{streak}D</tspan><tspan fill="{MUTED}"> STREAK</tspan>'
        f'<tspan fill="{BORDER}">  |  </tspan>'
        f'<tspan fill="{TEXT}" font-weight="700">{peak_day}</tspan><tspan fill="{MUTED}"> PEAK</tspan>'
        f'</text>',
    ]

    months: list[tuple[int, str]] = []
    last_month = None
    for i, week in enumerate(weeks):
        d = date.fromisoformat(week["firstDay"])
        if d.month != last_month and (i == 0 or d.day <= 7):
            months.append((i, d.strftime("%b").upper()))
            last_month = d.month
    if len(months) > 1 and months[1][0] - months[0][0] < 3:
        months.pop(0)
    for i, name in months:
        parts.append(
            f'<text x="{LEFT + i * PITCH}" y="{TOP - 11}" font-family="{FONT_MONO}" font-size="10" letter-spacing="0.6" fill="{MUTED}">{name}</text>'
        )

    for row, label in ((1, "M"), (3, "W"), (5, "F")):
        parts.append(
            f'<text x="26" y="{TOP + row * PITCH + CELL - 2}" font-family="{FONT_MONO}" font-size="10" fill="{MUTED}">{label}</text>'
        )

    for i, week in enumerate(weeks):
        for day in week["contributionDays"]:
            n = day["contributionCount"]
            tip = f'{n} contribution{"" if n == 1 else "s"} on {day["date"]}'
            parts.append(
                f'<rect x="{LEFT + i * PITCH}" y="{TOP + day["weekday"] * PITCH}" width="{CELL}" height="{CELL}" rx="2" '
                f'fill="{LEVELS[day["contributionLevel"]]}"><title>{tip}</title></rect>'
            )

    ly = height - 25
    lx = width - 22 - 5 * PITCH - 88
    parts.append(f'<text x="{lx}" y="{ly + 10}" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.6" fill="{MUTED}">LOW</text>')
    for j, color in enumerate(LEVELS.values()):
        parts.append(
            f'<rect x="{lx + 32 + j * PITCH}" y="{ly}" width="{CELL}" height="{CELL}" rx="2" fill="{color}"/>'
        )
    parts.append(
        f'<text x="{lx + 32 + 5 * PITCH + 5}" y="{ly + 10}" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.6" fill="{MUTED}">HIGH</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts), total


def build_languages(repo_nodes: list[dict]) -> tuple[str, int]:
    totals: dict[str, int] = {}
    stars = 0
    for node in repo_nodes:
        stars += node.get("stargazerCount", 0)
        for edge in node.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            if name in EXCLUDED_LANGS:
                continue
            totals[name] = totals.get(name, 0) + edge["size"]

    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    grand = sum(v for _, v in ordered) or 1
    owned_count = len(repo_nodes)

    width, height = 920, 108
    bar_x, bar_y, bar_w, bar_h = 22, 50, width - 44, 12

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Code language share across {owned_count} public repositories">',
        '<defs><clipPath id="barClip"><rect x="22" y="50" width="876" height="12" rx="2"/></clipPath></defs>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>',
        f'<rect x="22" y="18" width="8" height="8" fill="{ACCENT}"/>',
        f'<text x="38" y="26" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="1.3" fill="{TEXT}">CODE LANGUAGE SHARE</text>',
        f'<text x="222" y="26" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.6" fill="{MUTED}">// EXCL. MARKUP &amp; CONFIG</text>',
        f'<text x="{width - 22}" y="26" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{MUTED}">'
        f'<tspan fill="{TEXT}" font-weight="700">{owned_count}</tspan> OWNED REPOS'
        f'<tspan fill="{BORDER}">  |  </tspan>'
        f'<tspan fill="{TEXT}" font-weight="700">{stars}</tspan> STARS</text>',
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2" fill="{EMPTY}"/>',
        '<g clip-path="url(#barClip)">',
    ]

    cx = float(bar_x)
    for idx, (name, size) in enumerate(ordered):
        seg_w = (size / grand) * bar_w
        if idx == len(ordered) - 1:
            seg_w = (bar_x + bar_w) - cx
        color = LANG_COLORS[idx % len(LANG_COLORS)]
        parts.append(f'<rect x="{cx:.1f}" y="{bar_y}" width="{max(seg_w - 1.5, 1):.1f}" height="{bar_h}" fill="{color}"/>')
        cx += seg_w
    parts.append("</g>")

    # Clean evenly-spaced legend row
    col_w = bar_w / max(len(ordered), 1)
    for idx, (name, size) in enumerate(ordered):
        pct = (size / grand) * 100
        lx = bar_x + idx * col_w
        color = LANG_COLORS[idx % len(LANG_COLORS)]
        parts.append(f'<rect x="{lx:.1f}" y="79" width="8" height="8" rx="1" fill="{color}"/>')
        parts.append(
            f'<text x="{lx + 14:.1f}" y="87" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">'
            f'{name} <tspan fill="{MUTED}">{pct:.1f}%</tspan></text>'
        )

    parts.append("</svg>")
    return "\n".join(parts), len(ordered)


def main() -> None:
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    username, contrib_target = sys.argv[1], sys.argv[2]
    lang_target = sys.argv[3] if len(sys.argv) == 4 else None

    data = fetch(username)
    contrib_svg, total = build_contributions(data["contributionsCollection"]["contributionCalendar"])
    with open(contrib_target, "w", encoding="utf-8") as fh:
        fh.write(contrib_svg)
    print(f"wrote {contrib_target} ({total} contributions)")

    if lang_target:
        lang_svg, n_langs = build_languages(data["repositories"]["nodes"])
        with open(lang_target, "w", encoding="utf-8") as fh:
            fh.write(lang_svg)
        print(f"wrote {lang_target} ({n_langs} languages)")


if __name__ == "__main__":
    main()
