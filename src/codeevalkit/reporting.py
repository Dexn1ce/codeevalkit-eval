"""Write machine-readable and reviewer-friendly evaluation reports."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

from codeevalkit.models import CandidateSummary, CandidateTaskResult, to_dict
from codeevalkit.scoring import WEIGHTS

METRIC_DEFINITIONS = {
    "correctness_score": "Percentage of standard (non-edge) test cases passed.",
    "robustness_score": "Percentage of edge-case tests passed.",
    "instruction_adherence_score": "Percentage of static checks passed for required function, required parameters, valid syntax, and restricted imports/calls.",
    "code_quality_score": "Percentage of lightweight AST hygiene checks passed: function docstring, no bare except, and no mutable default arguments.",
    "overall_score": "Weighted score: correctness 65%, robustness 15%, instruction adherence 15%, code quality 5%. Human review scores are reported separately and are not included.",
}


def _svg_chart(summaries: list[CandidateSummary]) -> str:
    width, height = 860, 360
    left, top, chart_width, row_height = 180, 64, 600, 70
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" rx="16" fill="#ffffff"/>',
        '<text x="32" y="34" font-family="Arial" font-size="20" font-weight="700" fill="#172033">Candidate benchmark scores</text>',
    ]
    for tick in range(0, 101, 20):
        x = left + chart_width * tick / 100
        pieces.append(f'<line x1="{x:.1f}" y1="54" x2="{x:.1f}" y2="315" stroke="#e7ebf2" stroke-width="1"/>')
        pieces.append(f'<text x="{x:.1f}" y="337" text-anchor="middle" font-family="Arial" font-size="11" fill="#667085">{tick}</text>')
    palette = ["#247a59", "#3976c6", "#d28b2d", "#8b6ac7", "#bf5b69"]
    for index, summary in enumerate(summaries):
        y = top + index * row_height
        color = palette[index % len(palette)]
        label = html.escape(summary.candidate)
        pieces.append(f'<text x="{left - 16}" y="{y + 23}" text-anchor="end" font-family="Arial" font-size="14" fill="#263247">{label}</text>')
        pieces.append(f'<rect x="{left}" y="{y}" width="{chart_width}" height="30" rx="7" fill="#edf1f6"/>')
        pieces.append(f'<rect x="{left}" y="{y}" width="{chart_width * summary.overall_score / 100:.1f}" height="30" rx="7" fill="{color}"/>')
        pieces.append(f'<text x="{left + chart_width + 12}" y="{y + 21}" font-family="Arial" font-size="14" font-weight="700" fill="#172033">{summary.overall_score:.1f}</text>')
    pieces.append('<text x="32" y="337" font-family="Arial" font-size="11" fill="#667085">Weighted score (0–100)</text>')
    pieces.append('</svg>')
    return "".join(pieces)


def write_reports(
    output_dir: Path,
    task_results: list[CandidateTaskResult],
    summaries: list[CandidateSummary],
    runner_name: str,
    timeout_seconds: float,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_data: dict[str, Any] = {
        "project": "CodeEvalKit",
        "schema_version": "1.0",
        "runner": runner_name,
        "timeout_seconds": timeout_seconds,
        "scoring_weights": WEIGHTS,
        "metric_definitions": METRIC_DEFINITIONS,
        "candidate_summaries": [to_dict(item) for item in summaries],
        "task_results": [to_dict(item) for item in task_results],
        "interpretation_note": "Reasoning quality and explanation alignment require human review; they are not inferred from code execution. Human review scores, when supplied, are shown separately and excluded from overall_score.",
    }

    json_path = output_dir / "report.json"
    json_path.write_text(json.dumps(report_data, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = output_dir / "case_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "candidate", "task_id", "case_id", "kind", "passed", "expected", "actual",
                "failure_category", "error_type", "error_message", "duration_ms",
            ],
        )
        writer.writeheader()
        for task_result in task_results:
            for case in task_result.cases:
                writer.writerow(
                    {
                        "candidate": case.candidate,
                        "task_id": case.task_id,
                        "case_id": case.case_id,
                        "kind": case.kind,
                        "passed": case.passed,
                        "expected": json.dumps(case.expected, ensure_ascii=False),
                        "actual": json.dumps(case.actual, ensure_ascii=False),
                        "failure_category": case.failure_category or "",
                        "error_type": case.error_type or "",
                        "error_message": case.error_message or "",
                        "duration_ms": case.duration_ms,
                    }
                )

    chart = _svg_chart(summaries)
    svg_path = output_dir / "candidate_scores.svg"
    svg_path.write_text(chart, encoding="utf-8")

    summary_rows = []
    for item in summaries:
        manual = (
            f"{item.human_review.average_overall_1_to_5:.2f}/5 ({item.human_review.review_count} reviews)"
            if item.human_review
            else "Not scored"
        )
        summary_rows.append(
            "<tr>"
            f"<td><strong>{html.escape(item.candidate)}</strong></td>"
            f"<td>{item.passed_cases}/{item.total_cases}</td>"
            f"<td>{item.correctness_score:.1f}%</td>"
            f"<td>{item.robustness_score:.1f}%</td>"
            f"<td>{item.instruction_adherence_score:.1f}%</td>"
            f"<td>{item.code_quality_score:.1f}%</td>"
            f"<td><strong>{item.overall_score:.1f}</strong></td>"
            f"<td>{html.escape(manual)}</td>"
            "</tr>"
        )

    case_rows = []
    for task_result in task_results:
        for case in task_result.cases:
            case_rows.append(
                "<tr>"
                f"<td>{html.escape(case.candidate)}</td>"
                f"<td>{html.escape(case.task_id)}</td>"
                f"<td>{html.escape(case.case_id)}</td>"
                f"<td>{html.escape(case.kind)}</td>"
                f"<td><span class='pill {'pass' if case.passed else 'fail'}'>{'PASS' if case.passed else 'FAIL'}</span></td>"
                f"<td>{case.duration_ms:.2f}</td>"
                f"<td>{html.escape(case.failure_category or '')}</td>"
                f"<td>{html.escape(case.error_type or '')}</td>"
                "</tr>"
            )

    html_doc = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CodeEvalKit Report</title>
<style>
:root {{ color-scheme: light; --ink:#172033; --muted:#667085; --line:#e5eaf1; --bg:#f5f7fb; }}
* {{ box-sizing:border-box; }} body {{ margin:0; background:var(--bg); color:var(--ink); font:14px/1.5 Arial, sans-serif; }}
main {{ max-width:1180px; margin:32px auto; padding:0 22px 40px; }}
header {{ background:#172033; color:#fff; border-radius:18px; padding:28px 32px; margin-bottom:22px; }}
header h1 {{ margin:0 0 6px; font-size:27px; }} header p {{ margin:0; color:#d5dbea; }}
.card {{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:20px; margin:18px 0; box-shadow:0 4px 16px rgba(20,35,60,.04); }}
h2 {{ margin:0 0 14px; font-size:18px; }} .muted {{ color:var(--muted); }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }} th,td {{ text-align:left; padding:10px 9px; border-bottom:1px solid var(--line); vertical-align:top; }} th {{ color:#526078; background:#f8faff; font-weight:700; }}
.pill {{ display:inline-block; border-radius:99px; padding:2px 8px; font-weight:700; font-size:11px; }} .pass {{ color:#176644; background:#e7f5ed; }} .fail {{ color:#a53737; background:#fdecec; }}
.chart {{ overflow-x:auto; }} .chart svg {{ width:100%; min-width:650px; height:auto; }}
.note {{ border-left:4px solid #3976c6; background:#f2f6fc; padding:12px 14px; border-radius:6px; color:#34425a; }}
footer {{ color:var(--muted); font-size:12px; padding:10px 2px; }}
</style></head><body><main>
<header><h1>CodeEvalKit</h1><p>Reproducible comparison of candidate coding solutions · Runner: {html.escape(runner_name)} · Timeout: {timeout_seconds:.1f}s per case</p></header>
<section class="card"><h2>Candidate score overview</h2><div class="chart">{chart}</div><p class="muted">Overall score is a weighted automated score. Human review is deliberately reported separately.</p></section>
<section class="card"><h2>Candidate comparison</h2><div style="overflow-x:auto"><table><thead><tr><th>Candidate</th><th>Tests</th><th>Correctness</th><th>Robustness</th><th>Instruction</th><th>Code quality</th><th>Overall</th><th>Human review</th></tr></thead><tbody>{''.join(summary_rows)}</tbody></table></div></section>
<section class="card"><h2>Case-level results</h2><div style="overflow-x:auto"><table><thead><tr><th>Candidate</th><th>Task</th><th>Case</th><th>Type</th><th>Result</th><th>Runtime ms</th><th>Failure category</th><th>Error</th></tr></thead><tbody>{''.join(case_rows)}</tbody></table></div></section>
<section class="card"><h2>Scoring methodology</h2><p><strong>Correctness:</strong> 65% · standard test pass rate</p><p><strong>Robustness:</strong> 15% · edge-case test pass rate</p><p><strong>Instruction adherence:</strong> 15% · required interface, syntax, restricted imports and calls</p><p><strong>Code quality:</strong> 5% · lightweight AST hygiene checks</p><div class="note">Reasoning quality and explanation alignment cannot be reliably inferred from code execution alone. Add a completed human-review JSON file to score those dimensions; they are not included in the automated overall score.</div></section>
<footer>Generated by CodeEvalKit. Local execution is intended for trusted sample code only; use the Docker runner for untrusted candidate code.</footer>
</main></body></html>'''
    html_path = output_dir / "report.html"
    html_path.write_text(html_doc, encoding="utf-8")

    return {"json": json_path, "csv": csv_path, "html": html_path, "svg": svg_path}
