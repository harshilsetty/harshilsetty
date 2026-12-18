"""Generate minimal dual-theme SVG assets for harshilsetty's GitHub profile."""

from __future__ import annotations

import html
import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
LOGIN = os.getenv("GITHUB_USERNAME", "harshilsetty")

THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "canvas": "#0d1117",
        "card": "#11161f",
        "card_alt": "#161b26",
        "border": "#21262d",
        "border_soft": "#1b2029",
        "text_primary": "#f0f6fc",
        "text_secondary": "#8b949e",
        "text_muted": "#6e7681",
        "accent": "#818cf8",
        "accent_soft": "#6366f1",
        "emerald": "#10b981",
        "pill_bg": "#18202c",
        "pill_border": "#263040",
        "grid_dot": "#262d38",
        "glow_opacity": "0.18",
    },
    "light": {
        "canvas": "#ffffff",
        "card": "#f8fafc",
        "card_alt": "#f1f5f9",
        "border": "#e2e8f0",
        "border_soft": "#eef2f6",
        "text_primary": "#0f172a",
        "text_secondary": "#475569",
        "text_muted": "#64748b",
        "accent": "#4f46e5",
        "accent_soft": "#6366f1",
        "emerald": "#059669",
        "pill_bg": "#ffffff",
        "pill_border": "#dbe3ee",
        "grid_dot": "#cbd5e1",
        "glow_opacity": "0.14",
    },
}

STACK_COLUMNS: List[Tuple[str, str, List[str]]] = [
    ("LANGUAGES", "#6366f1", ["Python", "TypeScript", "C++", "Java", "SQL"]),
    ("AI & ML", "#10b981", ["PyTorch", "YOLOv8", "XGBoost", "RAG", "ChromaDB"]),
    ("BACKEND & DATA", "#3b82f6", ["FastAPI", "Node.js", "PostgreSQL", "pgvector", "REST"]),
    ("FRONTEND & CLOUD", "#f59e0b", ["Next.js", "React", "Docker", "GCP", "Actions"]),
]

SANS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO_FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
""".strip()


def resolve_token() -> str:
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if token:
        return token.strip()
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    except Exception as exc:
        raise RuntimeError(
            "Unable to resolve GITHUB_TOKEN from environment or `gh auth token`."
        ) from exc


def fetch_github_stats(login: str, token: str) -> Dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "harshilsetty-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")

    user = data["data"]["user"]
    contrib = user["contributionsCollection"]
    calendar = contrib["contributionCalendar"]

    weeks = [
        sum(day["contributionCount"] for day in week["contributionDays"])
        for week in calendar["weeks"]
    ]
    recent_weeks = weeks[-26:] if len(weeks) >= 26 else weeks

    repo_nodes = user["repositories"]["nodes"]
    lang_bytes: Dict[str, Tuple[int, str]] = {}
    for repo in repo_nodes:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"].get("color") or "#8b949e"
            size = int(edge["size"])
            prev_size, prev_color = lang_bytes.get(name, (0, color))
            lang_bytes[name] = (prev_size + size, prev_color or color)

    sorted_langs = sorted(
        ((name, size, color) for name, (size, color) in lang_bytes.items() if size > 0),
        key=lambda item: item[1],
        reverse=True,
    )
    total_lang_size = sum(item[1] for item in sorted_langs) or 1
    top_langs = sorted_langs[:5]
    if len(sorted_langs) > 5:
        other_size = sum(item[1] for item in sorted_langs[5:])
        top_langs.append(("Other", other_size, "#6e7681"))

    languages = [
        {
            "name": name,
            "pct": round((size / total_lang_size) * 100.0, 1),
            "ratio": size / total_lang_size,
            "color": color,
        }
        for name, size, color in top_langs
    ]

    return {
        "public_repos": int(user["repositories"]["totalCount"]),
        "total_contributions": int(calendar["totalContributions"]),
        "total_commits": int(contrib["totalCommitContributions"]),
        "recent_weeks": recent_weeks,
        "languages": languages,
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def smooth_sparkline_paths(
    values: List[int], x0: float, y0: float, width: float, height: float
) -> Tuple[str, str, Tuple[float, float]]:
    if not values:
        values = [0, 0]
    if len(values) == 1:
        values = [values[0], values[0]]

    max_val = max(max(values), 1)
    step_x = width / (len(values) - 1)
    pts: List[Tuple[float, float]] = []
    for idx, val in enumerate(values):
        px = x0 + idx * step_x
        py = y0 + height - (val / max_val) * (height - 6.0) - 2.0
        pts.append((round(px, 2), round(py, 2)))

    line_cmds = [f"M {pts[0][0]} {pts[0][1]}"]
    for i in range(1, len(pts)):
        x_prev, y_prev = pts[i - 1]
        x_curr, y_curr = pts[i]
        cx = round((x_prev + x_curr) / 2.0, 2)
        line_cmds.append(f"C {cx} {y_prev}, {cx} {y_curr}, {x_curr} {y_curr}")

    line_d = " ".join(line_cmds)
    baseline_y = round(y0 + height, 2)
    area_d = f"{line_d} L {pts[-1][0]} {baseline_y} L {pts[0][0]} {baseline_y} Z"
    peak_pt = max(pts, key=lambda p: -p[1])
    return line_d, area_d, peak_pt


def render_hero(theme_name: str, t: Dict[str, str]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="240" viewBox="0 0 900 240" role="img" aria-label="Harshil Somisetty — AI Systems and Full-Stack Engineer">
  <defs>
    <pattern id="dot-grid-{theme_name}" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1" fill="{t['grid_dot']}" opacity="0.45" />
    </pattern>
    <radialGradient id="ambient-indigo-{theme_name}" cx="78%" cy="32%" r="48%">
      <stop offset="0%" stop-color="{t['accent_soft']}" stop-opacity="{t['glow_opacity']}" />
      <stop offset="100%" stop-color="{t['card']}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="ambient-emerald-{theme_name}" cx="22%" cy="85%" r="42%">
      <stop offset="0%" stop-color="{t['emerald']}" stop-opacity="0.10" />
      <stop offset="100%" stop-color="{t['card']}" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="accent-line-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_soft']}" stop-opacity="0.9" />
      <stop offset="55%" stop-color="{t['emerald']}" stop-opacity="0.7" />
      <stop offset="100%" stop-color="{t['accent_soft']}" stop-opacity="0" />
    </linearGradient>
    <style>
      .mono {{ font-family: {MONO_FONT}; }}
      .sans {{ font-family: {SANS_FONT}; }}
      @keyframes pulseDot {{
        0%, 100% {{ opacity: 1; transform: scale(1); }}
        50% {{ opacity: 0.45; transform: scale(0.85); }}
      }}
      @keyframes orbitSpin {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes nodeGlow {{
        0%, 100% {{ opacity: 0.95; }}
        50% {{ opacity: 0.4; }}
      }}
      .live-dot {{ transform-origin: 42px 46px; animation: pulseDot 2.8s ease-in-out infinite; }}
      .orbit-ring {{ transform-origin: 738px 120px; animation: orbitSpin 42s linear infinite; }}
      .node-a {{ animation: nodeGlow 3.2s ease-in-out infinite; }}
      .node-b {{ animation: nodeGlow 3.2s ease-in-out 1.1s infinite; }}
      .node-c {{ animation: nodeGlow 3.2s ease-in-out 2.2s infinite; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="899" height="239" rx="16" fill="{t['card']}" stroke="{t['border']}" />
  <rect x="1" y="1" width="898" height="238" rx="15.5" fill="url(#dot-grid-{theme_name})" />
  <rect x="1" y="1" width="898" height="238" rx="15.5" fill="url(#ambient-indigo-{theme_name})" />
  <rect x="1" y="1" width="898" height="238" rx="15.5" fill="url(#ambient-emerald-{theme_name})" />
  <rect x="36" y="1" width="240" height="2" rx="1" fill="url(#accent-line-{theme_name})" />

  <!-- Minimal Constellation / System Topology Graphic -->
  <g fill="none">
    <circle cx="738" cy="120" r="82" stroke="{t['border']}" stroke-width="1" />
    <circle cx="738" cy="120" r="56" stroke="{t['border']}" stroke-width="1" stroke-dasharray="4 6" class="orbit-ring" />
    <circle cx="738" cy="120" r="28" stroke="{t['accent_soft']}" stroke-width="1" stroke-opacity="0.45" />
    <line x1="668" y1="88" x2="738" y2="74" stroke="{t['border']}" stroke-width="1.2" />
    <line x1="738" y1="74" x2="804" y2="104" stroke="{t['accent_soft']}" stroke-width="1.2" stroke-opacity="0.65" />
    <line x1="668" y1="88" x2="712" y2="152" stroke="{t['border']}" stroke-width="1.2" />
    <line x1="712" y1="152" x2="784" y2="164" stroke="{t['emerald']}" stroke-width="1.2" stroke-opacity="0.65" />
    <line x1="738" y1="120" x2="804" y2="104" stroke="{t['border']}" stroke-width="1.2" />
    <line x1="738" y1="120" x2="712" y2="152" stroke="{t['border']}" stroke-width="1.2" />
    <line x1="738" y1="74" x2="738" y2="120" stroke="{t['accent_soft']}" stroke-width="1.2" stroke-opacity="0.55" />
    <line x1="784" y1="164" x2="804" y2="104" stroke="{t['border']}" stroke-width="1.2" />
  </g>
  <g>
    <circle cx="738" cy="120" r="6" fill="{t['accent_soft']}" />
    <circle cx="738" cy="120" r="11" fill="none" stroke="{t['accent']}" stroke-opacity="0.35" />
    <circle cx="668" cy="88" r="4" fill="{t['text_secondary']}" class="node-a" />
    <circle cx="738" cy="74" r="4.5" fill="{t['accent']}" class="node-b" />
    <circle cx="804" cy="104" r="4" fill="{t['emerald']}" class="node-c" />
    <circle cx="712" cy="152" r="4" fill="{t['accent']}" class="node-a" />
    <circle cx="784" cy="164" r="4" fill="{t['emerald']}" class="node-b" />
  </g>

  <!-- Editorial Header -->
  <circle cx="42" cy="46" r="7" fill="{t['emerald']}" fill-opacity="0.18" />
  <circle cx="42" cy="46" r="3.5" fill="{t['emerald']}" class="live-dot" />
  <text x="58" y="50" fill="{t['text_secondary']}" font-size="11" font-weight="600" letter-spacing="1.6" class="mono">AI SYSTEMS · COMPUTER VISION · FULL-STACK</text>

  <text x="36" y="104" fill="{t['text_primary']}" font-size="36" font-weight="700" letter-spacing="-0.8" class="sans">Harshil Somisetty</text>
  <text x="36" y="136" fill="{t['text_secondary']}" font-size="14.5" font-weight="400" class="sans">Building real-time perception, geospatial ML, and evidence-grounded</text>
  <text x="36" y="158" fill="{t['text_secondary']}" font-size="14.5" font-weight="400" class="sans">decision-support systems engineered for production reliability.</text>

  <line x1="36" y1="184" x2="540" y2="184" stroke="{t['border_soft']}" stroke-width="1" />
  <text x="36" y="206" fill="{t['text_muted']}" font-size="11" font-weight="500" letter-spacing="1.1" class="mono">INDIA  ·  PYTHON  ·  TYPESCRIPT  ·  PYTORCH  ·  FASTAPI  ·  NEXT.JS</text>
</svg>
"""


def render_metrics(theme_name: str, t: Dict[str, str], stats: Dict[str, Any]) -> str:
    line_d, area_d, peak_pt = smooth_sparkline_paths(
        stats["recent_weeks"], x0=36.0, y0=126.0, width=386.0, height=56.0
    )

    # Multi-segment language bar (x=496..864, width=368)
    bar_x = 496.0
    bar_y = 66.0
    bar_w = 368.0
    bar_h = 10.0
    langs = stats["languages"]
    gap = 2.0
    usable_w = max(bar_w - gap * max(len(langs) - 1, 0), 10.0)

    bar_rects: List[str] = []
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        seg_w = max(round(usable_w * lang["ratio"], 2), 3.0)
        if idx == len(langs) - 1:
            seg_w = max(round((bar_x + bar_w) - cursor_x, 2), 2.0)
        bar_rects.append(
            f'<rect x="{round(cursor_x, 2)}" y="{bar_y}" width="{seg_w}" height="{bar_h}" fill="{html.escape(lang["color"])}" />'
        )
        cursor_x += seg_w + gap

    legend_items: List[str] = []
    for idx, lang in enumerate(langs[:6]):
        col = idx % 2
        row = idx // 2
        lx = 496 + col * 188
        ly = 106 + row * 34
        name_esc = html.escape(lang["name"])
        color_esc = html.escape(lang["color"])
        pct_str = f"{lang['pct']:.1f}%"
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color_esc}" />'
            f'<text x="{lx + 16}" y="{ly}" fill="{t["text_primary"]}" font-size="12.5" font-weight="500" class="sans">{name_esc}</text>'
            f'<text x="{lx + 168}" y="{ly}" text-anchor="end" fill="{t["text_secondary"]}" font-size="12" font-weight="500" class="mono">{pct_str}</text>'
        )

    bar_markup = "\n    ".join(bar_rects)
    legend_markup = "\n  ".join(legend_items)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="240" viewBox="0 0 900 240" role="img" aria-label="GitHub Engineering Telemetry and Language Distribution">
  <defs>
    <linearGradient id="spark-fill-{theme_name}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['emerald']}" stop-opacity="0.28" />
      <stop offset="100%" stop-color="{t['emerald']}" stop-opacity="0.0" />
    </linearGradient>
    <clipPath id="lang-bar-clip-{theme_name}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
    </clipPath>
    <style>
      .mono {{ font-family: {MONO_FONT}; }}
      .sans {{ font-family: {SANS_FONT}; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="899" height="239" rx="16" fill="{t['card']}" stroke="{t['border']}" />
  <line x1="460" y1="26" x2="460" y2="214" stroke="{t['border']}" stroke-width="1" />

  <!-- Left Panel: Engineering Telemetry -->
  <text x="36" y="42" fill="{t['text_muted']}" font-size="10.5" font-weight="600" letter-spacing="1.4" class="mono">ENGINEERING TELEMETRY</text>
  <text x="422" y="42" text-anchor="end" fill="{t['text_muted']}" font-size="10.5" font-weight="500" letter-spacing="1.0" class="mono">26W CADENCE</text>

  <text x="36" y="82" fill="{t['text_primary']}" font-size="26" font-weight="700" class="sans">{stats['public_repos']}</text>
  <text x="36" y="100" fill="{t['text_secondary']}" font-size="11.5" class="sans">Public Repos</text>

  <text x="172" y="82" fill="{t['text_primary']}" font-size="26" font-weight="700" class="sans">{stats['total_contributions']}</text>
  <text x="172" y="100" fill="{t['text_secondary']}" font-size="11.5" class="sans">Contributions · 1Y</text>

  <text x="316" y="82" fill="{t['text_primary']}" font-size="26" font-weight="700" class="sans">{stats['total_commits']}</text>
  <text x="316" y="100" fill="{t['text_secondary']}" font-size="11.5" class="sans">Commits · 1Y</text>

  <line x1="36" y1="182" x2="422" y2="182" stroke="{t['border_soft']}" stroke-width="1" />
  <path d="{area_d}" fill="url(#spark-fill-{theme_name})" />
  <path d="{line_d}" fill="none" stroke="{t['emerald']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
  <circle cx="{peak_pt[0]}" cy="{peak_pt[1]}" r="3.5" fill="{t['emerald']}" stroke="{t['card']}" stroke-width="1.5" />

  <text x="36" y="208" fill="{t['text_muted']}" font-size="10.5" letter-spacing="0.8" class="mono">AUTO-SYNCED · {html.escape(stats['updated_utc'])} UTC</text>

  <!-- Right Panel: Language Distribution -->
  <text x="496" y="42" fill="{t['text_muted']}" font-size="10.5" font-weight="600" letter-spacing="1.4" class="mono">LANGUAGE DISTRIBUTION</text>
  <text x="864" y="42" text-anchor="end" fill="{t['text_muted']}" font-size="10.5" font-weight="500" letter-spacing="1.0" class="mono">BY CODEBASE</text>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t['border_soft']}" />
  <g clip-path="url(#lang-bar-clip-{theme_name})">
    {bar_markup}
  </g>

  {legend_markup}
  <text x="496" y="208" fill="{t['text_muted']}" font-size="10.5" letter-spacing="0.6" class="mono">AGGREGATED ACROSS PUBLIC NON-FORK REPOSITORIES</text>
</svg>
"""


def render_stack(theme_name: str, t: Dict[str, str]) -> str:
    col_w = 211
    gap = 18
    start_x = 0
    cards: List[str] = []

    for idx, (title, dot_color, items) in enumerate(STACK_COLUMNS):
        cx = start_x + idx * (col_w + gap)
        pill_elements: List[str] = []
        pill_x = cx + 16
        pill_y = 54
        max_right = cx + col_w - 14

        for item in items:
            est_w = max(len(item) * 6.8 + 18, 42)
            if pill_x + est_w > max_right:
                pill_x = cx + 16
                pill_y += 30
            esc_item = html.escape(item)
            pill_elements.append(
                f'<rect x="{pill_x:.1f}" y="{pill_y}" width="{est_w:.1f}" height="23" rx="6" '
                f'fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" />'
                f'<text x="{pill_x + est_w / 2:.1f}" y="{pill_y + 15.2}" text-anchor="middle" '
                f'fill="{t["text_primary"]}" font-size="11.2" font-weight="500" class="sans">{esc_item}</text>'
            )
            pill_x += est_w + 7

        pills_markup = "\n    ".join(pill_elements)
        cards.append(
            f'<rect x="{cx + 0.5}" y="0.5" width="{col_w - 1}" height="145" rx="14" '
            f'fill="{t["card"]}" stroke="{t["border"]}" />'
            f'<circle cx="{cx + 21}" cy="27" r="3.5" fill="{dot_color}" />'
            f'<text x="{cx + 31}" y="31" fill="{t["text_muted"]}" font-size="10.5" font-weight="600" '
            f'letter-spacing="1.2" class="mono">{html.escape(title)}</text>\n    {pills_markup}'
        )

    cards_markup = "\n  ".join(cards)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="146" viewBox="0 0 900 146" role="img" aria-label="Core Engineering Stack">
  <defs>
    <style>
      .mono {{ font-family: {MONO_FONT}; }}
      .sans {{ font-family: {SANS_FONT}; }}
    </style>
  </defs>
  {cards_markup}
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    token = resolve_token()
    stats = fetch_github_stats(LOGIN, token)

    for theme_name, theme_tokens in THEMES.items():
        (ASSETS_DIR / f"hero-{theme_name}.svg").write_text(
            render_hero(theme_name, theme_tokens), encoding="utf-8"
        )
        (ASSETS_DIR / f"metrics-{theme_name}.svg").write_text(
            render_metrics(theme_name, theme_tokens, stats), encoding="utf-8"
        )
        (ASSETS_DIR / f"stack-{theme_name}.svg").write_text(
            render_stack(theme_name, theme_tokens), encoding="utf-8"
        )

    print(
        f"Generated 6 profile SVGs for @{LOGIN}: "
        f"{stats['public_repos']} repos, {stats['total_contributions']} contributions (1Y), "
        f"{len(stats['languages'])} languages."
    )


if __name__ == "__main__":
    main()
