"""Coordinate static checks, isolated execution, comparisons, and scoring."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from codeevalkit.models import CaseResult, CandidateTaskResult, Task
from codeevalkit.runner import DockerRunner, LocalRunner
from codeevalkit.static_analysis import analyze_source


class EvaluationError(RuntimeError):
    """Raised when the evaluation cannot be started or completed."""


def values_equal(actual: Any, expected: Any, tolerance: float = 1e-8) -> bool:
    """Compare JSON-compatible values, allowing small floating-point differences."""
    if isinstance(actual, bool) or isinstance(expected, bool):
        return actual is expected
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return abs(float(actual) - float(expected)) <= tolerance
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            values_equal(left, right, tolerance) for left, right in zip(actual, expected)
        )
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            values_equal(actual[key], expected[key], tolerance) for key in actual
        )
    return actual == expected


def _case_passed(outcome: Any, expected: Any, expected_error: str | None) -> bool:
    if expected_error:
        return not outcome.ok and outcome.error_type == expected_error
    return outcome.ok and values_equal(outcome.result, expected)


def _failure_category(outcome: Any, expected_error: str | None, static_failure: bool = False) -> str | None:
    """Map a failed case to a transparent, reproducible failure taxonomy."""
    if static_failure:
        return "INSTRUCTION_ADHERENCE"
    if outcome is None:
        return "WORKER_ERROR"
    if outcome.timed_out or (outcome.error_type and "Timeout" in outcome.error_type):
        return "TIMEOUT"
    if expected_error:
        if outcome.ok:
            return "EXPECTED_EXCEPTION_MISSING"
        if outcome.error_type != expected_error:
            return "UNEXPECTED_EXCEPTION"
        return None
    if not outcome.ok:
        return "RUNTIME_ERROR"
    return "OUTPUT_MISMATCH"


def evaluate(
    tasks: list[Task],
    candidates: list[Path],
    runner_name: str = "local",
    timeout_seconds: float = 2.0,
    docker_image: str = "python:3.12-slim",
) -> list[CandidateTaskResult]:
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero")
    if runner_name == "local":
        runner: LocalRunner | DockerRunner = LocalRunner()
    elif runner_name == "docker":
        runner = DockerRunner(image=docker_image)
    else:
        raise ValueError("runner_name must be 'local' or 'docker'")

    results: list[CandidateTaskResult] = []
    for candidate_path in candidates:
        candidate_name = candidate_path.stem
        for task in tasks:
            static_checks = analyze_source(candidate_path, task)
            static_ok = all(check.passed for check in static_checks if check.category == "instruction")
            task_result = CandidateTaskResult(
                candidate=candidate_name,
                task_id=task.task_id,
                static_checks=static_checks,
            )

            if not static_ok:
                outcomes = [None] * len(task.cases)
            elif isinstance(runner, LocalRunner):
                # One process per task keeps trusted local demo runs fast. The
                # local batch timeout covers the complete task, not each case.
                outcomes = runner.run_many(
                    solution_path=candidate_path,
                    function_name=task.function_name,
                    cases=[{"args": case.args} for case in task.cases],
                    timeout_seconds=timeout_seconds,
                )
            else:
                # Docker uses a fresh container for every case.
                outcomes = [
                    runner.run(
                        solution_path=candidate_path,
                        function_name=task.function_name,
                        args=case.args,
                        timeout_seconds=timeout_seconds,
                    )
                    for case in task.cases
                ]

            for case, outcome in zip(task.cases, outcomes):
                if outcome is None:
                    task_result.cases.append(
                        CaseResult(
                            candidate=candidate_name,
                            task_id=task.task_id,
                            case_id=case.case_id,
                            kind=case.kind,
                            passed=False,
                            expected=case.expected if case.expected_error is None else {"error": case.expected_error},
                            failure_category="INSTRUCTION_ADHERENCE",
                            error_type="StaticCheckFailed",
                            error_message="Candidate failed one or more instruction-adherence checks",
                        )
                    )
                    continue
                passed = _case_passed(outcome, case.expected, case.expected_error)
                task_result.cases.append(
                    CaseResult(
                        candidate=candidate_name,
                        task_id=task.task_id,
                        case_id=case.case_id,
                        kind=case.kind,
                        passed=passed,
                        expected=case.expected if case.expected_error is None else {"error": case.expected_error},
                        actual=outcome.result if outcome.ok else None,
                        failure_category=None if passed else _failure_category(outcome, case.expected_error),
                        error_type=outcome.error_type,
                        error_message=outcome.error_message,
                        duration_ms=round(outcome.duration_ms, 3),
                    )
                )
            results.append(task_result)
    return results
