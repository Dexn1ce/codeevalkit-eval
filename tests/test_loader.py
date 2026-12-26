import json
from pathlib import Path

import pytest

from codeevalkit.loader import BenchmarkFormatError, load_task, load_tasks

ROOT = Path(__file__).resolve().parents[1]


def test_loads_all_sample_tasks():
    tasks = load_tasks(ROOT / "data" / "tasks")
    assert {task.task_id for task in tasks} == {"moving_average", "aggregate_by_category"}
    assert sum(len(task.cases) for task in tasks) == 12


def test_rejects_case_without_expected_value(tmp_path):
    invalid = {
        "task_id": "invalid",
        "title": "Invalid task",
        "prompt": "Do a thing",
        "function_name": "do_thing",
        "required_parameters": ["value"],
        "cases": [{"case_id": "one", "kind": "standard", "args": {"value": 1}}],
    }
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(invalid), encoding="utf-8")
    with pytest.raises(BenchmarkFormatError, match="exactly one"):
        load_task(path)


def test_loads_human_reviews_by_candidate(tmp_path):
    from codeevalkit.loader import load_reviews

    path = tmp_path / "reviews.json"
    path.write_text(
        json.dumps(
            {
                "reviews": [
                    {
                        "candidate": "candidate_alpha",
                        "scores": {
                            "reasoning_quality": 4,
                            "explanation_alignment": 5,
                            "maintainability": 4,
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    reviews = load_reviews(path)
    assert len(reviews["candidate_alpha"]) == 1


def test_rejects_human_review_score_outside_one_to_five(tmp_path):
    from codeevalkit.loader import load_reviews

    path = tmp_path / "reviews.json"
    path.write_text(
        json.dumps(
            {
                "reviews": [
                    {
                        "candidate": "candidate_alpha",
                        "scores": {"reasoning_quality": 6},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(BenchmarkFormatError, match="between 1 and 5"):
        load_reviews(path)
