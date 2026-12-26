"""Execution backends for candidate functions.

The local backend is convenient for trusted examples but is NOT a security
sandbox. Use the Docker backend for untrusted candidate code.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from codeevalkit.models import RunOutcome

WORKER_SCRIPT = r'''
import contextlib
import importlib.util
import json
import sys

payload = json.load(sys.stdin)
try:
    spec = importlib.util.spec_from_file_location("candidate_solution", payload["solution_path"])
    if spec is None or spec.loader is None:
        raise ImportError("Could not load candidate solution")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    function = getattr(module, payload["function_name"])
    with contextlib.redirect_stdout(sys.stderr):
        value = function(**payload["args"])
    print(json.dumps({"ok": True, "result": value}, allow_nan=False))
except Exception as exc:
    print(json.dumps({
        "ok": False,
        "error_type": type(exc).__name__,
        "error_message": str(exc)[:500]
    }))
'''

BATCH_WORKER_SCRIPT = r'''
import contextlib
import importlib.util
import json
import sys
import time

payload = json.load(sys.stdin)
results = []
for index, case in enumerate(payload["cases"]):
    started = time.perf_counter()
    try:
        module_name = f"candidate_solution_{index}"
        spec = importlib.util.spec_from_file_location(module_name, payload["solution_path"])
        if spec is None or spec.loader is None:
            raise ImportError("Could not load candidate solution")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        function = getattr(module, payload["function_name"])
        with contextlib.redirect_stdout(sys.stderr):
            value = function(**case["args"])
        encoded = json.dumps(value, allow_nan=False)
        results.append({"ok": True, "result": json.loads(encoded), "duration_ms": (time.perf_counter() - started) * 1000})
    except Exception as exc:
        results.append({
            "ok": False,
            "error_type": type(exc).__name__,
            "error_message": str(exc)[:500],
            "duration_ms": (time.perf_counter() - started) * 1000
        })
print(json.dumps(results, allow_nan=False))
'''


def _minimal_environment(home: Path) -> dict[str, str]:
    keep = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
    env = {key: value for key, value in os.environ.items() if key in keep}
    env.update(
        {
            "HOME": str(home),
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    return env


def _parse_worker_output(stdout: str, stderr: str, elapsed_ms: float) -> RunOutcome:
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return RunOutcome(
            ok=False,
            error_type="WorkerError",
            error_message=(stderr.strip() or "Candidate worker returned no JSON output")[:500],
            duration_ms=elapsed_ms,
        )
    try:
        data = json.loads(lines[-1])
    except json.JSONDecodeError:
        return RunOutcome(
            ok=False,
            error_type="WorkerError",
            error_message=f"Could not parse worker output: {lines[-1][:300]}",
            duration_ms=elapsed_ms,
        )
    if data.get("ok"):
        return RunOutcome(ok=True, result=data.get("result"), duration_ms=elapsed_ms)
    return RunOutcome(
        ok=False,
        error_type=str(data.get("error_type", "CandidateError")),
        error_message=str(data.get("error_message", "Candidate execution failed"))[:500],
        duration_ms=elapsed_ms,
    )


class LocalRunner:
    """Run trusted candidate code in temporary Python subprocesses.

    `run` creates one subprocess per case. `run_many` is faster for trusted demo
    fixtures: it creates one subprocess per task and applies a timeout to the
    complete batch. Neither method is a security sandbox.
    """

    def run(
        self,
        solution_path: Path,
        function_name: str,
        args: dict[str, Any],
        timeout_seconds: float,
    ) -> RunOutcome:
        with tempfile.TemporaryDirectory(prefix="codeevalkit-") as temp_name:
            workdir = Path(temp_name)
            copied_solution = workdir / "solution.py"
            shutil.copy2(solution_path, copied_solution)
            payload = {
                "solution_path": str(copied_solution),
                "function_name": function_name,
                "args": args,
            }
            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    [sys.executable, "-I", "-B", "-c", WORKER_SCRIPT],
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    cwd=workdir,
                    env=_minimal_environment(workdir),
                    timeout=timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                elapsed = (time.perf_counter() - started) * 1000
                return RunOutcome(
                    ok=False,
                    error_type="TimeoutError",
                    error_message=f"Execution exceeded {timeout_seconds:.2f} seconds",
                    duration_ms=elapsed,
                    timed_out=True,
                )
            elapsed = (time.perf_counter() - started) * 1000
            if completed.returncode != 0:
                return RunOutcome(
                    ok=False,
                    error_type="WorkerError",
                    error_message=(completed.stderr.strip() or f"Worker exited with {completed.returncode}")[:500],
                    duration_ms=elapsed,
                )
            return _parse_worker_output(completed.stdout, completed.stderr, elapsed)

    def run_many(
        self,
        solution_path: Path,
        function_name: str,
        cases: list[dict[str, Any]],
        timeout_seconds: float,
    ) -> list[RunOutcome]:
        """Run trusted task cases in one worker process for faster local demos.

        The timeout applies to the complete batch (timeout_seconds multiplied by
        case count), not independently to each case. Use DockerRunner for
        untrusted submissions requiring per-case process isolation.
        """
        if not cases:
            return []
        with tempfile.TemporaryDirectory(prefix="codeevalkit-batch-") as temp_name:
            workdir = Path(temp_name)
            copied_solution = workdir / "solution.py"
            shutil.copy2(solution_path, copied_solution)
            payload = {
                "solution_path": str(copied_solution),
                "function_name": function_name,
                "cases": cases,
            }
            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    [sys.executable, "-I", "-B", "-c", BATCH_WORKER_SCRIPT],
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    cwd=workdir,
                    env=_minimal_environment(workdir),
                    timeout=timeout_seconds * len(cases),
                    check=False,
                )
            except subprocess.TimeoutExpired:
                elapsed = (time.perf_counter() - started) * 1000
                return [
                    RunOutcome(
                        ok=False,
                        error_type="BatchTimeoutError",
                        error_message=f"Task batch exceeded {timeout_seconds * len(cases):.2f} seconds",
                        duration_ms=elapsed / len(cases),
                        timed_out=True,
                    )
                    for _ in cases
                ]
            elapsed = (time.perf_counter() - started) * 1000
            if completed.returncode != 0:
                message = (completed.stderr.strip() or f"Worker exited with {completed.returncode}")[:500]
                return [
                    RunOutcome(ok=False, error_type="WorkerError", error_message=message, duration_ms=elapsed / len(cases))
                    for _ in cases
                ]
            try:
                raw_results = json.loads(completed.stdout.splitlines()[-1])
            except (json.JSONDecodeError, IndexError):
                message = f"Could not parse batch worker output: {completed.stdout[-300:]}"
                return [
                    RunOutcome(ok=False, error_type="WorkerError", error_message=message, duration_ms=elapsed / len(cases))
                    for _ in cases
                ]
            if not isinstance(raw_results, list) or len(raw_results) != len(cases):
                return [
                    RunOutcome(ok=False, error_type="WorkerError", error_message="Batch worker returned an unexpected result count", duration_ms=elapsed / len(cases))
                    for _ in cases
                ]
            return [
                RunOutcome(
                    ok=bool(raw.get("ok")),
                    result=raw.get("result"),
                    error_type=raw.get("error_type"),
                    error_message=raw.get("error_message"),
                    duration_ms=float(raw.get("duration_ms", 0.0)),
                )
                for raw in raw_results
            ]


class DockerRunner:
    """Run candidate code in a network-disabled, resource-limited Docker container.

    Docker must be installed and available on PATH. Each case is run in a new
    container. The source directory is mounted read-only; /tmp is writable.
    """

    def __init__(self, image: str = "python:3.12-slim") -> None:
        self.image = image

    def run(
        self,
        solution_path: Path,
        function_name: str,
        args: dict[str, Any],
        timeout_seconds: float,
    ) -> RunOutcome:
        docker = shutil.which("docker")
        if not docker:
            return RunOutcome(
                ok=False,
                error_type="DockerUnavailable",
                error_message="Docker executable was not found on PATH",
            )

        with tempfile.TemporaryDirectory(prefix="codeevalkit-docker-") as temp_name:
            workdir = Path(temp_name).resolve()
            os.chmod(workdir, 0o755)
            copied_solution = workdir / "solution.py"
            shutil.copy2(solution_path, copied_solution)
            os.chmod(copied_solution, 0o644)
            payload = {
                "solution_path": "/workspace/solution.py",
                "function_name": function_name,
                "args": args,
            }
            command = [
                docker, "run", "--rm", "--network=none", "--memory=128m", "--cpus=0.5",
                "--pids-limit=64", "--read-only", "--tmpfs=/tmp:rw,nosuid,nodev,size=16m",
                "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                "--mount", f"type=bind,source={workdir},target=/workspace,readonly",
                "-w", "/workspace", self.image, "python", "-I", "-B", "-c", WORKER_SCRIPT,
            ]
            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    command,
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    timeout=timeout_seconds + 10,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                elapsed = (time.perf_counter() - started) * 1000
                return RunOutcome(
                    ok=False,
                    error_type="DockerTimeoutError",
                    error_message=f"Docker execution exceeded {timeout_seconds + 10:.2f} seconds",
                    duration_ms=elapsed,
                    timed_out=True,
                )
            elapsed = (time.perf_counter() - started) * 1000
            if completed.returncode != 0:
                message = completed.stderr.strip() or f"Docker exited with {completed.returncode}"
                return RunOutcome(
                    ok=False,
                    error_type="DockerExecutionError",
                    error_message=message[:500],
                    duration_ms=elapsed,
                )
            return _parse_worker_output(completed.stdout, completed.stderr, elapsed)
