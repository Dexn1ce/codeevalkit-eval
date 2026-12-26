"""Load and validate benchmark task definitions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from codeevalkit.models import Task, TestCase


class BenchmarkFormatError(ValueError):
    """Raised when a task or review file does not match the expected schema."""


def _require(data: dict[str, Any], key: str, expected_type: type) -> Any:
    if key not in data:
        raise BenchmarkFormatError(f"Missing required field: {key}")
    value = data[key]
    if not isinstance(value, expected_type):
        raise BenchmarkFormatError(
            f"Field '{key}' must be {expected_type.__name__}, got {type(value).__name__}"
        )
    return value


def load_task(path: Path) -> Task:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BenchmarkFormatError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise BenchmarkFormatError(f"Task file must contain a JSON object: {path}")

    task_id = _require(data, "task_id", str)
    title = _require(data, "title", str)
    prompt = _require(data, "prompt", str)
    function_name = _require(data, "function_name", str)
    required_parameters = _require(data, "required_parameters", list)
    raw_cases = _require(data, "cases", list)

    if not task_id or not function_name:
        raise BenchmarkFormatError("task_id and function_name cannot be empty")
    if not all(isinstance(item, str) for item in required_parameters):
        raise BenchmarkFormatError("required_parameters must contain only strings")
    if not raw_cases:
        raise BenchmarkFormatError(f"Task '{task_id}' must define at least one case")

    cases: list[TestCase] = []
    seen_case_ids: set[str] = set()
    for index, raw in enumerate(raw_cases):
        if not isinstance(raw, dict):
            raise BenchmarkFormatError(f"Case {index} in '{task_id}' must be an object")
        case_id = _require(raw, "case_id", str)
        kind = _require(raw, "kind", str)
        args = _require(raw, "args", dict)
        if kind not in {"standard", "edge"}:
            raise BenchmarkFormatError(
                f"Case '{case_id}' in '{task_id}' must have kind 'standard' or 'edge'"
            )
        if case_id in seen_case_ids:
            raise BenchmarkFormatError(f"Duplicate case_id '{case_id}' in '{task_id}'")
        seen_case_ids.add(case_id)

        has_expected = "expected" in raw
        has_expected_error = "expected_error" in raw
        if has_expected == has_expected_error:
            raise BenchmarkFormatError(
                f"Case '{case_id}' must define exactly one of 'expected' or 'expected_error'"
            )
        expected_error = raw.get("expected_error")
        if expected_error is not None and not isinstance(expected_error, str):
            raise BenchmarkFormatError(f"expected_error for '{case_id}' must be a string")

        cases.append(
            TestCase(
                case_id=case_id,
                kind=kind,
                args=args,
                expected=raw.get("expected"),
                expected_error=expected_error,
                description=str(raw.get("description", "")),
            )
        )

    forbidden_imports = data.get("forbidden_imports", [])
    forbidden_calls = data.get("forbidden_calls", [])
    if not isinstance(forbidden_imports, list) or not all(
        isinstance(item, str) for item in forbidden_imports
    ):
        raise BenchmarkFormatError("forbidden_imports must be a list of strings")
    if not isinstance(forbidden_calls, list) or not all(
        isinstance(item, str) for item in forbidden_calls
    ):
        raise BenchmarkFormatError("forbidden_calls must be a list of strings")

    return Task(
        task_id=task_id,
        title=title,
        prompt=prompt,
        function_name=function_name,
        required_parameters=tuple(required_parameters),
        cases=tuple(cases),
        forbidden_imports=tuple(forbidden_imports),
        forbidden_calls=tuple(forbidden_calls),
    )


def load_tasks(directory: Path) -> list[Task]:
    if not directory.exists() or not directory.is_dir():
        raise BenchmarkFormatError(f"Task directory does not exist: {directory}")
    files = sorted(directory.glob("*.json"))
    if not files:
        raise BenchmarkFormatError(f"No .json task files found in {directory}")
    tasks = [load_task(path) for path in files]
    ids = [task.task_id for task in tasks]
    if len(ids) != len(set(ids)):
        raise BenchmarkFormatError("Task IDs must be unique")
    return tasks


def load_candidates(directory: Path) -> list[Path]:
    if not directory.exists() or not directory.is_dir():
        raise BenchmarkFormatError(f"Candidate directory does not exist: {directory}")
    candidates = sorted(path for path in directory.glob("*.py") if not path.name.startswith("_"))
    if not candidates:
        raise BenchmarkFormatError(f"No candidate .py files found in {directory}")
    return candidates


def load_reviews(path: Path | None) -> dict[str, list[dict[str, Any]]]:
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BenchmarkFormatError(f"Invalid review JSON in {path}: {exc}") from exc
    reviews = data.get("reviews") if isinstance(data, dict) else None
    if not isinstance(reviews, list):
        raise BenchmarkFormatError("Review file must contain a 'reviews' list")

    grouped: dict[str, list[dict[str, Any]]] = {}
    allowed_scores = {"reasoning_quality", "explanation_alignment", "maintainability"}
    for index, review in enumerate(reviews):
        if not isinstance(review, dict):
            raise BenchmarkFormatError(f"Review {index} must be an object")
        candidate = review.get("candidate")
        scores = review.get("scores")
        if not isinstance(candidate, str) or not isinstance(scores, dict):
            raise BenchmarkFormatError(f"Review {index} requires candidate and scores")
        if not scores or not set(scores).issubset(allowed_scores):
            raise BenchmarkFormatError(
                f"Review {index} scores must use: {', '.join(sorted(allowed_scores))}"
            )
        normalized = dict(review)
        for key, score in scores.items():
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not 1 <= score <= 5:
                raise BenchmarkFormatError(
                    f"Review {index} score '{key}' must be a number between 1 and 5"
                )
        grouped.setdefault(candidate, []).append(normalized)
    return grouped
