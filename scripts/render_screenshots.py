"""Render PNG snapshots from a completed CodeEvalKit JSON report.

Install the optional visualization dependency first:
    python -m pip install matplotlib
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="Path to reports/demo/report.json")
    parser.add_argument("--out", type=Path, default=Path("docs/screenshots"))
    args = parser.parse_args()

    data = json.loads(args.report.read_text(encoding="utf-8"))
    summaries = data["candidate_summaries"]
    args.out.mkdir(parents=True, exist_ok=True)

    names = [item["candidate"] for item in summaries]
    overall = [item["overall_score"] for item in summaries]
    passed = [item["passed_cases"] for item in summaries]
    total = [item["total_cases"] for item in summaries]
    standard = [item["correctness_score"] for item in summaries]
    edge = [item["robustness_score"] for item in summaries]

    fig, axes = plt.subplots(2, 1, figsize=(11, 8), constrained_layout=True)
    fig.suptitle("CodeEvalKit — Candidate Comparison\nDemo fixtures only · Human reasoning review is separate", fontsize=15, fontweight="bold")

    bars = axes[0].barh(names, overall)
    axes[0].set_xlim(0, 105)
    axes[0].set_xlabel("Weighted score (0–100)")
    axes[0].set_title("Overall automated benchmark score")
    axes[0].grid(axis="x", alpha=0.22)
    axes[0].invert_yaxis()
    for bar, value in zip(bars, overall):
        axes[0].text(value + 1, bar.get_y() + bar.get_height() / 2, f"{value:.2f}", va="center")

    x = range(len(names))
    width = 0.36
    axes[1].bar([i - width / 2 for i in x], standard, width, label="Standard correctness")
    axes[1].bar([i + width / 2 for i in x], edge, width, label="Edge-case robustness")
    axes[1].set_ylim(0, 110)
    axes[1].set_ylabel("Pass rate (%)")
    axes[1].set_xticks(list(x), [f"{name}\n{p}/{t} tests" for name, p, t in zip(names, passed, total)])
    axes[1].set_title("Standard versus edge-case performance")
    axes[1].legend(loc="lower right")
    axes[1].grid(axis="y", alpha=0.22)

    output = args.out / "benchmark_dashboard.png"
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)

    outcome_fig, outcome_ax = plt.subplots(figsize=(10, 4.5), constrained_layout=True)
    positions = list(range(len(names)))
    outcome_ax.barh(positions, passed, label="Passed cases")
    outcome_ax.barh(positions, [t - p for t, p in zip(total, passed)], left=passed, label="Failed cases")
    outcome_ax.set_yticks(positions, names)
    outcome_ax.invert_yaxis()
    outcome_ax.set_xlim(0, max(total) + 1)
    outcome_ax.set_xlabel("Test cases (12 per candidate)")
    outcome_ax.set_title("Case-level outcomes across the demonstration candidates")
    outcome_ax.legend(loc="lower right")
    outcome_ax.grid(axis="x", alpha=0.22)
    for y, p, t in zip(positions, passed, total):
        outcome_ax.text(p + 0.08, y, f"{p}/{t}", va="center", fontsize=9)
    outcome_path = args.out / "case_outcomes.png"
    outcome_fig.savefig(outcome_path, dpi=170, bbox_inches="tight")
    plt.close(outcome_fig)

    print(f"Saved screenshot: {output.resolve()}")
    print(f"Saved screenshot: {outcome_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
