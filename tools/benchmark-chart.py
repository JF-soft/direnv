#!/usr/bin/env python3
"""Render benchmark medians as a grouped bar chart SVG.

Usage:
    python3 tools/benchmark-chart.py DATA.json OUT.svg

The JSON file holds one entry per platform, each with the scenario names and
one series per runtime. The same file can be extended with more platforms
(for example Omarchy) and the chart regenerated.
"""

from __future__ import annotations

import html
import json
import math
import sys


def nice_max(value: float) -> float:
    if value <= 0:
        return 1
    magnitude = 10 ** int(math.log10(value))
    for step in (1, 2, 5, 10):
        candidate = step * magnitude
        if candidate >= value:
            return candidate
    return 10 * magnitude


def render(data: dict) -> str:
    platforms = data["platforms"]
    series_count = max(len(p["series"]) for p in platforms)
    panel_height = 360
    top = 110
    width = 1200
    height = top + panel_height * len(platforms) + 30
    x1, x2 = 110, 1140
    chart_width = x2 - x1

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="600" y="36" text-anchor="middle" font-family="sans-serif" '
        f'font-size="22" font-weight="bold">{html.escape(data["title"])}</text>',
        '<text x="600" y="60" text-anchor="middle" font-family="sans-serif" '
        f'font-size="13" fill="#555">{html.escape(data["subtitle"])}</text>',
    ]

    legend_start = 600 - (series_count * 150) // 2
    for index, series in enumerate(platforms[0]["series"]):
        x = legend_start + index * 150
        out.append(f'<rect x="{x}" y="76" width="14" height="14" fill="{series["color"]}"/>')
        out.append(
            f'<text x="{x + 20}" y="88" font-family="sans-serif" font-size="13">'
            f"{html.escape(series['label'])}</text>"
        )

    for panel_index, platform in enumerate(platforms):
        panel_top = top + panel_index * panel_height
        chart_top = panel_top + 45
        chart_bottom = panel_top + 290
        chart_height = chart_bottom - chart_top
        scenarios = platform["scenarios"]
        values = [value for series in platform["series"] for value in series["values"]]
        vmax = nice_max(max(values))

        out.append(
            f'<text x="{x1}" y="{panel_top + 22}" font-family="sans-serif" '
            f'font-size="17" font-weight="bold">{html.escape(platform["name"])}</text>'
        )
        for tick in range(5):
            y = chart_bottom - chart_height * tick / 4
            label = vmax * tick / 4
            out.append(f'<line x1="{x1}" y1="{y:.1f}" x2="{x2}" y2="{y:.1f}" stroke="#dddddd"/>')
            out.append(
                f'<text x="{x1 - 8}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-family="sans-serif" font-size="11" fill="#666">{label:g}</text>'
            )
        out.append(
            f'<line x1="{x1}" y1="{chart_bottom}" x2="{x2}" y2="{chart_bottom}" stroke="#333"/>'
        )

        group_width = chart_width / len(scenarios)
        count = len(platform["series"])
        bar_width = min(50, (group_width - 30) / count)
        gap = 6
        total_width = count * bar_width + (count - 1) * gap
        for index, scenario in enumerate(scenarios):
            center = x1 + group_width * (index + 0.5)
            start = center - total_width / 2
            for series_index, series in enumerate(platform["series"]):
                value = series["values"][index]
                bar_height = chart_height * value / vmax
                x = start + series_index * (bar_width + gap)
                y = chart_bottom - bar_height
                out.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" '
                    f'height="{bar_height:.1f}" fill="{series["color"]}"/>'
                )
                out.append(
                    f'<text x="{x + bar_width / 2:.1f}" y="{y - 5:.1f}" '
                    f'text-anchor="middle" font-family="sans-serif" font-size="11">{value}</text>'
                )
            out.append(
                f'<text x="{center:.1f}" y="{chart_bottom + 20}" text-anchor="middle" '
                f'font-family="sans-serif" font-size="12">{html.escape(scenario)}</text>'
            )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    with open(sys.argv[1], encoding="utf-8") as source:
        data = json.load(source)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as target:
        target.write(render(data))


if __name__ == "__main__":
    main()
