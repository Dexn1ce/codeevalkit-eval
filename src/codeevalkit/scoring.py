"""Scoring logic with transparent, configurable metric definitions."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Any

from codeevalkit.models import (
    CandidateSummary,
    CandidateTaskResult,
    HumanReviewSummary,
)

WEIGHTS = {
    "correctness": 0.65,
    "robustness": 0.15,
    "instruction_adherence": 0.15,
    "code_quality": 0.05,
}


def _percentage(passed: int, total: int) -> float:
    return round((passed / total) * 100, 2) if total else 0.0


def summarize_candidates(
    task_results: list[CandidateTaskResult],
    reviews: dict[str, list[dict[str, Any]]] | None = None,
) -> list[CandidateSummary]:
    grouped: dict[str, list[CandidateTaskResult]] = defaultdict(list)
    for result in task_results:
        grouped[result.candidate].append(result)

    summaries: list[CandidateSummary] = []
    for candidate, results in sorted(grouped.items()):
        cases = [case for result in results for case in result.cases]
        standard = [case for case in cases if case.kind == "standard"]
        edge = [case for case in cases if case.kind == "edge"]
        checks = [check for result in results for check in result.static_checks]
        instruction_checks = [check for check in checks if check.category == "instruction"]
        quality_checks = [check for check in checks if check.category == "quality"]

        correctness = _percentage(sum(case.passed for case in standard), len(standard))
        robustness = _percentage(sum(case.passed for case in edge), len(edge))
        instruction = _percentage(sum(check.passed for check in instruction_checks), len(instruction_checks))
        quality = _percentage(sum(check.passed for check in quality_checks), len(quality_checks))
        overall = round(
            correctness * WEIGHTS["correctness"]
            + robustness * WEIGHTS["robustness"]
            + instruction * WEIGHTS["instruction_adherence"]
            + quality * WEIGHTS["code_quality"],
            2,
        )

        human_summary = None
        candidate_reviews = (reviews or {}).get(candidate, [])
        if candidate_reviews:
            score_names = sorted(
                {name for review in candidate_reviews for name in review["scores"]}
            )
            average_scores = {
                name: round(
                    mean(
                        review["scores"][name]
                        for review in candidate_reviews
                        if name in review["scores"]
                    ),
                    2,
                )
                for name in score_names
            }
            all_scores = [
                score
                for review in candidate_reviews
                for score in review["scores"].values()
            ]
            human_summary = HumanReviewSummary(
                review_count=len(candidate_reviews),
                average_scores=average_scores,
                average_overall_1_to_5=round(mean(all_scores), 2),
            )

        summaries.append(
            CandidateSummary(
                candidate=candidate,
                total_cases=len(cases),
                passed_cases=sum(case.passed for case in cases),
                failed_cases=len(cases) - sum(case.passed for case in cases),
                standard_total=len(standard),
                standard_passed=sum(case.passed for case in standard),
                edge_total=len(edge),
                edge_passed=sum(case.passed for case in edge),
                correctness_score=correctness,
                robustness_score=robustness,
                instruction_adherence_score=instruction,
                code_quality_score=quality,
                overall_score=overall,
                human_review=human_summary,
            )
        )
    return sorted(summaries, key=lambda item: (-item.overall_score, item.candidate))
