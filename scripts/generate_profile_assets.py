"""Generate dark-slate GitHub Contribution Activity Graph SVG for harshilsetty."""

from __future__ import annotations

import html
import json
import os
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
LOGIN = os.getenv("GITHUB_USERNAME", "harshilsetty")

SANS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO_FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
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


def fetch_calendar(login: str, token: str) -> Dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "harshilsetty-activity-graph-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")

    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days: List[Tuple[str, int]] = []
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            days.append((str(day["date"]), int(day["contributionCount"])))

    recent_days = days[-31:] if len(days) >= 31 else days
    return {
        "total_1y": int(calendar["totalContributions"]),
        "days": recent_days,
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def nice_ceil(max_val: int) -> int:
    if max_val <= 4:
        return 4
    step = 1
    for candidate in (2, 4, 5, 10, 15, 20, 25, 50, 100):
        if candidate * 4 >= max_val:
            step = candidate
            break
    else:
        step = max(1, (max_val + 3) // 4)
    return step * 4


def smooth_paths(
    days: List[Tuple[str, int]], x0: float, y0: float, width: float, height: float, y_max: int
) -> Tuple[str, str, List[Tuple[float, float, str, int]]]:
    if not days:
        days = [("1970-01-01", 0), ("1970-01-02", 0)]
    elif len(days) == 1:
        days = [days[0], days[0]]

    step_x = width / (len(days) - 1)
    pts: List[Tuple[float, float, str, int]] = []
    for idx, (date_str, count) in enumerate(days):
        px = round(x0 + idx * step_x, 2)
        py = round(y0 + height - (count / y_max) * height, 2)
        pts.append((px, py, date_str, count))

    line_cmds = [f"M {pts[0][0]} {pts[0][1]}"]
    for i in range(1, len(pts)):
        x_prev, y_prev, _, _ = pts[i - 1]
        x_curr, y_curr, _, _ = pts[i]
        cx = round((x_prev + x_curr) / 2.0, 2)
        line_cmds.append(f"C {cx} {y_prev}, {cx} {y_curr}, {x_curr} {y_curr}")

    line_d = " ".join(line_cmds)
    bottom_y = round(y0 + height, 2)
    area_d = f"{line_d} L {pts[-1][0]} {bottom_y} L {pts[0][0]} {bottom_y} Z"
    return line_d, area_d, pts


def render_activity_graph(cal: Dict[str, Any]) -> str:
    days: List[Tuple[str, int]] = cal["days"]
    raw_max = max((c for _, c in days), default=0)
    y_max = nice_ceil(raw_max)

    x0, y0 = 64.0, 74.0
    plot_w, plot_h = 992.0, 148.0
    line_d, area_d, pts = smooth_paths(days, x0, y0, plot_w, plot_h, y_max)

    grid_lines: List[str] = []
    for step_idx in range(5):
        frac = step_idx / 4.0
        gy = round(y0 + plot_h - frac * plot_h, 2)
        val = int(round(frac * y_max))
        dash = "" if step_idx == 0 else ' stroke-dasharray="4 5"'
        grid_lines.append(
            f'<line x1="{x0}" y1="{gy}" x2="{x0 + plot_w}" y2="{gy}" stroke="#1E293B" stroke-width="1"{dash} />'
            f'<text x="{x0 - 12}" y="{gy + 4}" text-anchor="end" fill="#64748B" font-size="11" class="mono">{val}</text>'
        )

    x_ticks: List[str] = []
    for idx, (px, _py, date_str, _cnt) in enumerate(pts):
        if idx % 5 == 0 or idx == len(pts) - 1:
            label = html.escape(date_str[5:])  # MM-DD
            x_ticks.append(
                f'<text x="{px}" y="{y0 + plot_h + 24}" text-anchor="middle" fill="#64748B" font-size="11" class="mono">{label}</text>'
            )

    nodes: List[str] = []
    for px, py, _date_str, cnt in pts:
        if cnt > 0:
            nodes.append(
                f'<circle cx="{px}" cy="{py}" r="5.5" fill="#A78BFA" fill-opacity="0.22" />'
                f'<circle cx="{px}" cy="{py}" r="3" fill="#A78BFA" stroke="#0A0A0F" stroke-width="1.2" />'
            )
        else:
            nodes.append(
                f'<circle cx="{px}" cy="{py}" r="2" fill="#3B82F6" fill-opacity="0.55" />'
            )

    meta_text = html.escape(
        f"{cal['total_1y']} contributions (1Y) · Updated {cal['updated_utc']} UTC"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="280" viewBox="0 0 1100 280" role="img" aria-label="Harshil Somisetty Contribution Activity Graph">
  <defs>
    <linearGradient id="areaGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.34" />
      <stop offset="100%" stop-color="#3B82F6" stop-opacity="0.01" />
    </linearGradient>
    <linearGradient id="lineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#3B82F6" />
      <stop offset="65%" stop-color="#60A5FA" />
      <stop offset="100%" stop-color="#A78BFA" />
    </linearGradient>
    <style>
      .sans {{ font-family: {SANS_FONT}; }}
      .mono {{ font-family: {MONO_FONT}; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="1099" height="279" rx="12" fill="#0A0A0F" stroke="#1E293B" stroke-width="1" />

  <text x="32" y="38" fill="#60A5FA" font-size="16" font-weight="600" class="sans">Harshil Somisetty&#39;s Contribution Graph</text>
  <text x="342" y="38" fill="#64748B" font-size="11.5" class="mono">· Last 31 Days</text>
  <text x="1068" y="38" text-anchor="end" fill="#94A3B8" font-size="11.5" class="mono">{meta_text}</text>

  <g>
    {chr(10).join("    " + g for g in grid_lines)}
  </g>

  <path d="{area_d}" fill="url(#areaGrad)" />
  <path d="{line_d}" fill="none" stroke="url(#lineGrad)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />

  <g>
    {chr(10).join("    " + n for n in nodes)}
  </g>

  <g>
    {chr(10).join("    " + x for x in x_ticks)}
  </g>
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    token = resolve_token()
    cal = fetch_calendar(LOGIN, token)
    svg = render_activity_graph(cal)
    ET.fromstring(svg)

    out_path = ASSETS_DIR / "activity-graph.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"Generated {out_path} for @{LOGIN}: {cal['total_1y']} contributions (1Y).")


if __name__ == "__main__":
    main()
