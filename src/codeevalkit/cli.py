"""Command-line interface for CodeEvalKit."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from codeevalkit import __version__
from codeevalkit.evaluator import evaluate
from codeevalkit.loader import BenchmarkFormatError, load_candidates, load_reviews, load_tasks
from codeevalkit.reporting import write_reports
from codeevalkit.scoring import summarize_candidates


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeevalkit",
        description="Evaluate and compare candidate Python coding solutions against JSON benchmarks.",
    )
    parser.add_argument("--version", action="version", version=f"CodeEvalKit {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    evaluate_parser = subparsers.add_parser("evaluate", help="Run the benchmark suite")
    evaluate_parser.add_argument("--tasks", type=Path, default=Path("data/tasks"))
    evaluate_parser.add_argument("--candidates", type=Path, default=Path("data/candidates"))
    evaluate_parser.add_argument("--out", type=Path, default=Path("reports/latest"))
    evaluate_parser.add_argument("--runner", choices=["local", "docker"], default="local")
    evaluate_parser.add_argument("--timeout", type=float, default=2.0, help="Per-case budget in seconds (local runner applies it to each task batch)")
    evaluate_parser.add_argument("--docker-image", default="python:3.12-slim")
    evaluate_parser.add_argument("--reviews", type=Path, default=None, help="Optional completed human-review JSON")
    return parser


def _print_summary(summaries: list) -> None:
    print("\nCodeEvalKit — candidate comparison")
    print("-" * 89)
    print(f"{'Candidate':<22} {'Pass':>8} {'Correct':>10} {'Robust':>10} {'Instruction':>12} {'Overall':>10}")
    print("-" * 89)
    for item in summaries:
        print(
            f"{item.candidate:<22} {item.passed_cases:>3}/{item.total_cases:<4} "
            f"{item.correctness_score:>8.1f}% {item.robustness_score:>8.1f}% "
            f"{item.instruction_adherence_score:>10.1f}% {item.overall_score:>9.1f}"
        )
    print("-" * 89)
    print("Human reasoning/explanation review: not scored unless a completed --reviews file is supplied.")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        try:
            tasks = load_tasks(args.tasks)
            candidates = load_candidates(args.candidates)
            reviews = load_reviews(args.reviews)
            results = evaluate(
                tasks=tasks,
                candidates=candidates,
                runner_name=args.runner,
                timeout_seconds=args.timeout,
                docker_image=args.docker_image,
            )
            summaries = summarize_candidates(results, reviews)
            paths = write_reports(args.out, results, summaries, args.runner, args.timeout)
        except (BenchmarkFormatError, OSError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

        _print_summary(summaries)
        print(f"\nReports written to: {args.out.resolve()}")
        for kind, path in paths.items():
            print(f"  {kind:<6} {path.name}")
        return 0
    parser.error("Unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
