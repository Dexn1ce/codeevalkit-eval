from pathlib import Path

from codeevalkit.runner import LocalRunner


def test_local_runner_executes_trusted_function(tmp_path):
    source = tmp_path / "candidate.py"
    source.write_text(
        'def add(a, b):\n    """Add two numbers."""\n    return a + b\n',
        encoding="utf-8",
    )
    outcome = LocalRunner().run(source, "add", {"a": 2, "b": 3}, timeout_seconds=3.0)
    assert outcome.ok
    assert outcome.result == 5


def test_local_runner_stops_timed_out_function(tmp_path):
    source = tmp_path / "candidate.py"
    source.write_text(
        'def wait_forever():\n    """Loop forever for timeout testing."""\n    while True:\n        pass\n',
        encoding="utf-8",
    )
    outcome = LocalRunner().run(source, "wait_forever", {}, timeout_seconds=0.15)
    assert not outcome.ok
    assert outcome.timed_out
    assert outcome.error_type == "TimeoutError"
