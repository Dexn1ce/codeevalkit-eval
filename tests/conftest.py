from pathlib import Path

import pytest

from codeevalkit.evaluator import evaluate
from codeevalkit.loader import load_candidates, load_tasks
from codeevalkit.scoring import summarize_candidates

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def benchmark_run():
    """Run the full demo benchmark once; share results across test modules."""
    tasks = load_tasks(ROOT / "data" / "tasks")
    candidates = load_candidates(ROOT / "data" / "candidates")
    results = evaluate(tasks, candidates, runner_name="local", timeout_seconds=2.0)
    summaries = summarize_candidates(results)
    return {"tasks": tasks, "candidates": candidates, "results": results, "summaries": summaries}
