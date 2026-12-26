"""Data models used by the evaluation engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class TestCase:
    case_id: str
    kind: str
    args: dict[str, Any]
    expected: Any = None
    expected_error: str | None = None
    description: str = ""


@dataclass(frozen=True)
class Task:
    task_id: str
    title: str
    prompt: str
    function_name: str
    required_parameters: tuple[str, ...]
    cases: tuple[TestCase, ...]
    forbidden_imports: tuple[str, ...] = ()
    forbidden_calls: tuple[str, ...] = ()


@dataclass
class RunOutcome:
    ok: bool
    result: Any = None
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0
    timed_out: bool = False


@dataclass
class StaticCheck:
    name: str
    passed: bool
    details: str
    category: str


@dataclass
class CaseResult:
    candidate: str
    task_id: str
    case_id: str
    kind: str
    passed: bool
    expected: Any
    actual: Any = None
    failure_category: str | None = None
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0


@dataclass
class CandidateTaskResult:
    candidate: str
    task_id: str
    cases: list[CaseResult] = field(default_factory=list)
    static_checks: list[StaticCheck] = field(default_factory=list)


@dataclass
class HumanReviewSummary:
    review_count: int
    average_scores: dict[str, float]
    average_overall_1_to_5: float


@dataclass
class CandidateSummary:
    candidate: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    standard_total: int
    standard_passed: int
    edge_total: int
    edge_passed: int
    correctness_score: float
    robustness_score: float
    instruction_adherence_score: float
    code_quality_score: float
    overall_score: float
    human_review: HumanReviewSummary | None = None


def to_dict(value: Any) -> Any:
    """Convert dataclasses recursively to JSON-serializable dictionaries."""
    if hasattr(value, "__dataclass_fields__"):
        return {key: to_dict(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): to_dict(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dict(item) for item in value]
    return value
