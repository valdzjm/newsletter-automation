"""
Step 4: Generate Charts
Reads data_points from brief.json and produces:
  - .tmp/charts/chart_01.png  (bar or line chart, JMV brand colors)
  - .tmp/stat_callouts.json   (single-value stats rendered as HTML blocks)
"""

import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

BRIEF_FILE = Path(".tmp/brief.json")
CHARTS_DIR = Path(".tmp/charts")
STAT_CALLOUTS_FILE = Path(".tmp/stat_callouts.json")

# JMV brand colors
NAVY = "#0A2342"
ROYAL = "#1477FF"
CYAN = "#29CCFF"
WHITE = "#FFFFFF"
GRAY = "#4D4D4D"


def setup_jmv_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": NAVY,
        "axes.facecolor": NAVY,
        "axes.edgecolor": "none",
        "axes.labelcolor": WHITE,
        "xtick.color": WHITE,
        "ytick.color": WHITE,
        "text.color": WHITE,
        "grid.color": "#1A3560",
        "grid.linestyle": "--",
        "grid.linewidth": 0.5,
        "font.family": "DejaVu Sans",
        "font.size": 11,
    })


def make_bar_chart(data_points: list, output_path: Path) -> None:
    labels = [dp["label"] for dp in data_points]
    values = [float(dp["value"]) for dp in data_points]
    unit = data_points[0].get("unit", "")

    fig_height = max(3.5, len(labels) * 0.9)
    fig, ax = plt.subplots(figsize=(7.5, fig_height))

    colors = [CYAN if i % 2 == 0 else ROYAL for i in range(len(labels))]
    bars = ax.barh(labels, values, color=colors, height=0.55, zorder=2)

    ax.set_xlim(0, max(values) * 1.25)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:g}{unit}"))
    ax.tick_params(axis="x", labelsize=10)
    ax.tick_params(axis="y", labelsize=11)
    ax.yaxis.set_tick_params(length=0)
    ax.xaxis.set_tick_params(length=0)
    ax.grid(axis="x", zorder=0)

    # Value labels at end of each bar
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_width() + max(values) * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{val:g}{unit}",
            va="center",
            ha="left",
            color=CYAN,
            fontsize=11,
            fontweight="bold",
        )

    # Cyan top border line
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.98, 0.98], transform=fig.transFigure,
                               color=CYAN, linewidth=2))

    plt.tight_layout(pad=1.5)
    plt.savefig(output_path, dpi=120, bbox_inches="tight",
                facecolor=NAVY, edgecolor="none")
    plt.close()
    print(f"  Bar chart saved: {output_path}")


def make_line_chart(data_points: list, output_path: Path) -> None:
    labels = [dp["label"] for dp in data_points]
    values = [float(dp["value"]) for dp in data_points]
    unit = data_points[0].get("unit", "")

    fig, ax = plt.subplots(figsize=(7.5, 4))

    ax.plot(labels, values, color=CYAN, linewidth=2.5, marker="o",
            markersize=8, markerfacecolor=CYAN, markeredgecolor=NAVY, markeredgewidth=2)

    ax.fill_between(range(len(labels)), values, alpha=0.15, color=CYAN)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=15, ha="right", fontsize=10)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:g}{unit}"))
    ax.grid(axis="y", zorder=0)

    fig.add_artist(plt.Line2D([0.02, 0.98], [0.98, 0.98], transform=fig.transFigure,
                               color=CYAN, linewidth=2))

    plt.tight_layout(pad=1.5)
    plt.savefig(output_path, dpi=120, bbox_inches="tight",
                facecolor=NAVY, edgecolor="none")
    plt.close()
    print(f"  Line chart saved: {output_path}")


def looks_like_time_series(data_points: list) -> bool:
    time_words = {"q1", "q2", "q3", "q4", "jan", "feb", "mar", "apr", "may", "jun",
                  "jul", "aug", "sep", "oct", "nov", "dec", "2020", "2021", "2022",
                  "2023", "2024", "2025", "2026", "year", "month"}
    return any(
        any(w in dp["label"].lower() for w in time_words)
        for dp in data_points
    )


def run() -> None:
    if not BRIEF_FILE.exists():
        print(f"ERROR: {BRIEF_FILE} not found.", file=sys.stderr)
        sys.exit(1)

    with open(BRIEF_FILE, encoding="utf-8") as f:
        brief = json.load(f)

    data_points = brief.get("data_points", [])

    if not data_points:
        print("WARNING: No data_points in brief.json. Skipping chart generation.")
        STAT_CALLOUTS_FILE.write_text("[]")
        return

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    setup_jmv_style()

    # When values span very different scales (e.g. 82% vs 8000+), skip bar chart
    # and render everything as individual stat callout cards instead.
    values = [float(dp["value"]) for dp in data_points]
    scale_ratio = max(values) / max(min(values), 1)
    mixed_scales = scale_ratio > 20  # e.g. 82 vs 8000 → ratio ~97

    stat_callouts = []
    chart_points = []

    for dp in data_points:
        is_round = float(dp["value"]) == int(float(dp["value"]))
        if mixed_scales or (is_round and len(data_points) > 1):
            stat_callouts.append(dp)
        if not mixed_scales:
            chart_points.append(dp)

    # Write stat callouts JSON (used by the HTML template)
    with open(STAT_CALLOUTS_FILE, "w", encoding="utf-8") as f:
        json.dump(stat_callouts, f, indent=2)
    print(f"  Stat callouts: {len(stat_callouts)} -> {STAT_CALLOUTS_FILE}")

    # Generate chart if 2+ data points
    if len(chart_points) >= 2:
        chart_path = CHARTS_DIR / "chart_01.png"
        if looks_like_time_series(chart_points):
            make_line_chart(chart_points, chart_path)
        else:
            make_bar_chart(chart_points, chart_path)
    elif len(chart_points) == 1:
        # Single point: just the stat callout is enough, no chart PNG needed
        print("  Only 1 data point — using stat callout card only (no chart PNG).")

    print("Chart generation complete.")


if __name__ == "__main__":
    run()
