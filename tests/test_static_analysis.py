from pathlib import Path

from codeevalkit.loader import load_tasks
from codeevalkit.static_analysis import analyze_source

ROOT = Path(__file__).resolve().parents[1]


def test_reference_candidate_passes_instruction_and_quality_checks():
    task = next(task for task in load_tasks(ROOT / "data" / "tasks") if task.task_id == "moving_average")
    checks = analyze_source(ROOT / "data" / "candidates" / "candidate_alpha.py", task)
    assert all(check.passed for check in checks)


def test_flags_missing_docstring_as_quality_not_instruction_failure():
    task = next(task for task in load_tasks(ROOT / "data" / "tasks") if task.task_id == "moving_average")
    checks = analyze_source(ROOT / "data" / "candidates" / "candidate_beta.py", task)
    docstring = next(check for check in checks if check.name == "function_docstring")
    assert not docstring.passed
    assert docstring.category == "quality"


def test_flags_restricted_imports(tmp_path):
    task = next(task for task in load_tasks(ROOT / "data" / "tasks") if task.task_id == "moving_average")
    source = tmp_path / "unsafe_candidate.py"
    source.write_text(
        "import subprocess\n\ndef moving_average(values, window):\n    return []\n",
        encoding="utf-8",
    )
    checks = analyze_source(source, task)
    restricted = next(check for check in checks if check.name == "restricted_imports")
    assert not restricted.passed
