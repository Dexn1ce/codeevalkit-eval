from codeevalkit.evaluator import values_equal
from codeevalkit.scoring import summarize_candidates


def test_nested_comparison_uses_float_tolerance():
    assert values_equal({"x": [1, 2.000000001]}, {"x": [1.0, 2.0]})
    assert not values_equal({"x": [1, 2.1]}, {"x": [1.0, 2.0]})
    assert not values_equal(True, 1)


def test_demo_benchmark_scores_expected_candidates(benchmark_run):
    summaries = {item.candidate: item for item in benchmark_run["summaries"]}

    assert summaries["candidate_alpha"].total_cases == 12
    assert summaries["candidate_alpha"].passed_cases == 12
    assert summaries["candidate_alpha"].overall_score == 100.0

    assert summaries["candidate_gamma"].passed_cases == 9
    assert summaries["candidate_gamma"].edge_passed == 5
    assert summaries["candidate_gamma"].overall_score == 94.38

    assert summaries["candidate_beta"].passed_cases == 6
    assert summaries["candidate_beta"].overall_score == 58.33


def test_human_review_is_reported_separately(benchmark_run):
    summaries = summarize_candidates(
        benchmark_run["results"],
        {
            "candidate_alpha": [
                {
                    "scores": {
                        "reasoning_quality": 4,
                        "explanation_alignment": 5,
                        "maintainability": 4,
                    }
                }
            ]
        },
    )
    alpha = next(item for item in summaries if item.candidate == "candidate_alpha")
    assert alpha.human_review is not None
    assert alpha.human_review.average_overall_1_to_5 == 4.33
    assert alpha.overall_score == 100.0


def test_failure_taxonomy_classifies_output_and_exception_failures(benchmark_run):
    cases = [
        case
        for task in benchmark_run["results"]
        for case in task.cases
        if case.candidate in {"candidate_beta", "candidate_gamma"}
    ]
    by_key = {(case.candidate, case.case_id): case for case in cases}
    assert by_key[("candidate_beta", "two_point_window")].failure_category == "OUTPUT_MISMATCH"
    assert by_key[("candidate_beta", "invalid_amount_rejected")].failure_category == "UNEXPECTED_EXCEPTION"
    assert by_key[("candidate_gamma", "zero_window_rejected")].failure_category == "EXPECTED_EXCEPTION_MISSING"
