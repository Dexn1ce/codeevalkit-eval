"""Transparent AST-based checks for interface adherence and basic code hygiene.

These checks are deliberately lightweight. They are not a security boundary and
cannot determine whether code is elegant or whether a model's reasoning is sound.
"""

from __future__ import annotations

import ast
from pathlib import Path

from codeevalkit.models import StaticCheck, Task

GLOBAL_FORBIDDEN_IMPORTS = {
    "socket",
    "requests",
    "urllib",
    "http",
    "subprocess",
    "multiprocessing",
}
GLOBAL_FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}


def analyze_source(source_path: Path, task: Task) -> list[StaticCheck]:
    source = source_path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=source_path.name)
    except SyntaxError as exc:
        return [
            StaticCheck("valid_python_syntax", False, f"Syntax error: {exc.msg}", "instruction"),
            StaticCheck("required_function", False, "Cannot inspect invalid Python source", "instruction"),
            StaticCheck("required_parameters", False, "Cannot inspect invalid Python source", "instruction"),
            StaticCheck("restricted_imports", False, "Cannot inspect invalid Python source", "instruction"),
            StaticCheck("restricted_calls", False, "Cannot inspect invalid Python source", "instruction"),
            StaticCheck("function_docstring", False, "Cannot inspect invalid Python source", "quality"),
            StaticCheck("no_bare_except", False, "Cannot inspect invalid Python source", "quality"),
            StaticCheck("no_mutable_defaults", False, "Cannot inspect invalid Python source", "quality"),
        ]

    checks: list[StaticCheck] = [
        StaticCheck("valid_python_syntax", True, "Python source parses successfully", "instruction")
    ]
    functions = {
        node.name: node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    function = functions.get(task.function_name)
    checks.append(
        StaticCheck(
            "required_function",
            function is not None,
            f"Function '{task.function_name}' " + ("is present" if function else "is missing"),
            "instruction",
        )
    )

    if function is not None:
        actual_parameters = [arg.arg for arg in function.args.posonlyargs + function.args.args]
        actual_parameters += [arg.arg for arg in function.args.kwonlyargs]
        missing = [name for name in task.required_parameters if name not in actual_parameters]
        checks.append(
            StaticCheck(
                "required_parameters",
                not missing,
                "All required parameters are present" if not missing else f"Missing: {', '.join(missing)}",
                "instruction",
            )
        )
        checks.append(
            StaticCheck(
                "function_docstring",
                ast.get_docstring(function) is not None,
                "Function has a docstring" if ast.get_docstring(function) else "Function docstring is missing",
                "quality",
            )
        )
    else:
        checks.append(
            StaticCheck("required_parameters", False, "Cannot inspect parameters because the function is missing", "instruction")
        )
        checks.append(
            StaticCheck("function_docstring", False, "Cannot inspect docstring because the function is missing", "quality")
        )

    forbidden_imports = GLOBAL_FORBIDDEN_IMPORTS | set(task.forbidden_imports)
    found_imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found_imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found_imports.add(node.module.split(".")[0])
    blocked_imports = sorted(found_imports & forbidden_imports)
    checks.append(
        StaticCheck(
            "restricted_imports",
            not blocked_imports,
            "No restricted imports found" if not blocked_imports else f"Restricted imports: {', '.join(blocked_imports)}",
            "instruction",
        )
    )

    forbidden_calls = GLOBAL_FORBIDDEN_CALLS | set(task.forbidden_calls)
    found_calls: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                found_calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute) and node.func.attr in {"system", "popen", "Popen"}:
                found_calls.add(node.func.attr)
    blocked_calls = sorted(found_calls)
    checks.append(
        StaticCheck(
            "restricted_calls",
            not blocked_calls,
            "No restricted calls found" if not blocked_calls else f"Restricted calls: {', '.join(blocked_calls)}",
            "instruction",
        )
    )

    has_bare_except = any(
        isinstance(node, ast.ExceptHandler) and node.type is None for node in ast.walk(tree)
    )
    checks.append(
        StaticCheck(
            "no_bare_except",
            not has_bare_except,
            "No bare except clauses" if not has_bare_except else "Bare except clause found",
            "quality",
        )
    )

    has_mutable_default = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            defaults = list(getattr(node.args, "defaults", [])) + [
                item for item in getattr(node.args, "kw_defaults", []) if item is not None
            ]
            if any(isinstance(item, (ast.List, ast.Dict, ast.Set)) for item in defaults):
                has_mutable_default = True
                break
    checks.append(
        StaticCheck(
            "no_mutable_defaults",
            not has_mutable_default,
            "No mutable default arguments" if not has_mutable_default else "Mutable default argument found",
            "quality",
        )
    )
    return checks
