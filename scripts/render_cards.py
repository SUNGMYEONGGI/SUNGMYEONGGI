#!/usr/bin/env python3
"""Render profile cards (commit time, GitHub stats, AI token usage) as light/dark SVGs.

Data comes from the public gists the existing jobs already keep fresh:
  productive-box (commit time), github-stats-box (stats), usage-to-gist.py (AI usage JSON).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
import urllib.request

from render_profile import PALETTES, write_atomic

ROOT = Path(__file__).resolve().parents[1]
COMMIT_GIST = "6dbeb453591c20f886cea4e50de6bfd3"
STATS_GIST = "c7b108d53662364ede1f79dab3fd6fd4"
AI_GIST = "2ae04e169e25232f70886a8164ea5bbb"
FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif'


def gist(gist_id):
    """A gist's files, keyed by filename."""
    request = urllib.request.Request(f"https://api.github.com/gists/{gist_id}", headers={"User-Agent": "profile-cards/1.0"})
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    with urllib.request.urlopen(request, timeout=30) as response:
        files = json.load(response)["files"]
    return files


def human(n):
    for unit, size in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= size:
            return f"{n / size:.1f}{unit}"
    return f"{n:,}"


def frame(width, height, p, title, subtitle, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
  <style>text {{ font-family: {FONT}; fill: {p['muted']}; font-size: 11px; }} .t {{ fill: {p['text']}; }}</style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{p['bg']}" stroke="{p['border']}"/>
  <text x="20" y="32" class="t" style="font-size:16px;font-weight:600">{escape(title)}</text>
  <text x="{width - 20}" y="32" text-anchor="end">{escape(subtitle)}</text>
{body}
</svg>
'''


def bar(x, y, width, frac, p, color=None):
    fill = max(width * frac, 3 if frac else 0)
    return (f'<rect x="{x}" y="{y}" width="{width}" height="8" rx="4" fill="{p["levels"][0]}"/>'
            f'<rect x="{x}" y="{y}" width="{fill:.1f}" height="8" rx="4" fill="{color or p["levels"][3]}"/>')


def parse_commits(files):
    name, content = next((k, v["content"]) for k, v in files.items())
    rows = re.findall(r"^(\S+)\s+(\w+)\s+(\d+) commits", content, re.M)
    return name, [(icon, label, int(count)) for icon, label, count in rows]


def commit_card(data, p):
    title, rows = data
    total = sum(c for *_, c in rows) or 1
    body = []
    for i, (icon, label, count) in enumerate(rows):
        y = 72 + i * 30
        frac = count / total
        body.append(f'<text x="20" y="{y}" class="t" style="font-size:13px">{icon}  {escape(label)}</text>')
        body.append(f'<text x="190" y="{y}" text-anchor="end">{count} commits</text>')
        body.append(bar(204, y - 8, 170, frac, p, p["levels"][4 if frac == max(c for *_, c in rows) / total else 3]))
        body.append(f'<text x="420" y="{y}" text-anchor="end" class="t">{frac * 100:.1f}%</text>')
    return frame(440, 72 + len(rows) * 30, p, title, "Commit time", "\n".join(body))


def parse_stats(files):
    content = next(v["content"] for v in files.values())
    return re.findall(r"^\S+\s+(?:Total )?(.+?):\s+(\S+)\s*$", content, re.M)


def stats_card(stats, p):
    body = []
    for i, (label, value) in enumerate(stats[:5]):
        row, col = divmod(i, 3)
        width = 128 if row == 0 else 196
        x = 20 + col * (width + 8)
        y = 50 + row * 66
        body.append(f'<rect x="{x}" y="{y}" width="{width}" height="56" rx="6" fill="{p["levels"][0]}"/>')
        body.append(f'<text x="{x + 12}" y="{y + 28}" class="t" style="font-size:20px;font-weight:600">{escape(value)}</text>')
        body.append(f'<text x="{x + 12}" y="{y + 45}">{escape(label)}</text>')
    return frame(440, 192, p, "GitHub Stats", "All time", "\n".join(body))


def ai_card(data, p):
    total = data["totalTokens"] or 1
    colors = [p["levels"][4], p["levels"][3], p["levels"][2], p["levels"][1], p["muted"]]
    body = []
    # One stacked bar for the agent split, legend underneath.
    x = 20.0
    for i, (name, tokens) in enumerate(data["agents"]):
        width = 860 * tokens / total
        if width >= 0.5:
            body.append(f'<rect x="{x:.1f}" y="48" width="{width:.1f}" height="12" fill="{colors[min(i, 4)]}"/>')
        x += width
    body.insert(0, '<clipPath id="r"><rect x="20" y="48" width="860" height="12" rx="6"/></clipPath><g clip-path="url(#r)">')
    body.append("</g>")
    lx = 20
    for i, (name, tokens) in enumerate(data["agents"][:5]):
        label = f"{name}  {human(tokens)} · {tokens / total * 100:.1f}%"
        body.append(f'<rect x="{lx}" y="76" width="10" height="10" rx="2" fill="{colors[min(i, 4)]}"/>')
        body.append(f'<text x="{lx + 16}" y="85" class="t">{escape(label)}</text>')
        lx += 30 + len(label) * 6.2

    # Left: top models.
    body.append('<text x="20" y="122" class="t" style="font-weight:600">Top models</text>')
    top = data["models"][:6]
    peak = top[0][1] if top else 1
    for i, (name, tokens) in enumerate(top):
        y = 146 + i * 22
        body.append(f'<text x="20" y="{y}" class="t">{escape(name)}</text>')
        body.append(bar(140, y - 8, 220, tokens / peak, p))
        body.append(f'<text x="420" y="{y}" text-anchor="end">{human(tokens)}</text>')

    # Right: last 30 days as columns.
    days = data["daily"]
    body.append(f'<text x="470" y="122" class="t" style="font-weight:600">Last {len(days)} days</text>')
    high = max((t for _, t in days), default=0) or 1
    step = 410 / max(len(days), 1)
    for i, (day, tokens) in enumerate(days):
        h = max(110 * tokens / high, 2 if tokens else 0)
        body.append(f'<rect x="{470 + i * step:.1f}" y="{256 - h:.1f}" width="{step - 3:.1f}" height="{h:.1f}" rx="2" fill="{p["levels"][3]}"><title>{day}: {tokens:,} tokens</title></rect>')
    if days:
        body.append(f'<text x="470" y="272">{days[0][0][5:]}</text><text x="880" y="272" text-anchor="end">{days[-1][0][5:]}</text>')
        body.append(f'<text x="880" y="122" text-anchor="end">peak {human(high)}/day</text>')
    updated = data["updatedAt"][:16].replace("T", " ")
    body.append(f'<text x="20" y="288">Updated {updated} UTC · via ccusage</text>')
    subtitle = f'{len(data["agents"])} AI tools · {data["range"][0]} → {data["range"][1]}'
    return frame(900, 304, p, f"{human(data['totalTokens'])} tokens with AI coding agents", subtitle, "\n".join(body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "assets")
    args = parser.parse_args()
    commits = parse_commits(gist(COMMIT_GIST))
    stats = parse_stats(gist(STATS_GIST))
    ai = json.loads(gist(AI_GIST)["03-data.json"]["content"])
    if not commits[1] or not stats or not ai.get("agents"):
        raise SystemExit("A source gist returned no parsable data; keeping the last good cards.")
    # Render everything before writing anything, so a failure keeps the last good files.
    outputs = {}
    for theme, p in PALETTES.items():
        outputs[f"card-commits-{theme}.svg"] = commit_card(commits, p)
        outputs[f"card-stats-{theme}.svg"] = stats_card(stats, p)
        outputs[f"card-ai-{theme}.svg"] = ai_card(ai, p)
    for name, svg in outputs.items():
        write_atomic(args.output / name, svg)
    print(f"Rendered {len(outputs)} cards at {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.")


if __name__ == "__main__":
    main()
