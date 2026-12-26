# Evaluation rubric

CodeEvalKit reports four automated dimensions and an optional human review.
The automated dimensions are intentionally transparent and deterministic.

| Dimension | Weight | Measurement |
|---|---:|---|
| Correctness | 65% | Standard test cases passed / standard test cases executed |
| Robustness | 15% | Edge-case tests passed / edge-case tests executed |
| Instruction adherence | 15% | Static checks passed for Python syntax, required function, required parameters, restricted imports, and restricted calls |
| Code quality | 5% | Static checks passed for function docstring, bare `except`, and mutable default arguments |

## Failure classification

Every failed case receives one deterministic category:

- `INSTRUCTION_ADHERENCE` — the candidate failed a required static interface or policy check.
- `TIMEOUT` — execution exceeded the configured timeout.
- `EXPECTED_EXCEPTION_MISSING` — a test expected an exception but the candidate returned normally.
- `UNEXPECTED_EXCEPTION` — the candidate raised a different exception type than expected.
- `RUNTIME_ERROR` — the candidate raised an exception for a case expecting a value.
- `OUTPUT_MISMATCH` — the candidate returned a value that did not match the expected result.

## Human-only dimensions

The framework does not claim to infer a model's hidden reasoning from source code. Reviewers may separately score these dimensions from 1 to 5:

- **Reasoning quality:** Is the candidate's submitted explanation coherent, relevant, and logically connected to the implementation?
- **Explanation alignment:** Does the explanation accurately describe what the code does, including limitations and edge cases?
- **Maintainability:** Is the implementation readable, appropriately decomposed, and straightforward to change?

A reviewer should inspect the candidate's natural-language rationale and implementation together. Human review scores are displayed separately and are not included in the automated overall score.

## Scoring formula

`overall = 0.65 × correctness + 0.15 × robustness + 0.15 × instruction_adherence + 0.05 × code_quality`

All four automated component scores are percentages from 0 to 100. The overall score is rounded to two decimal places.

## Important limitations

- Static AST checks are lightweight policy and hygiene checks, not a complete security analyzer or semantic code-quality judge.
- Passing benchmark cases demonstrates performance on this benchmark only; it does not prove general model quality.
- The included candidate files are hand-authored illustrative implementations with seeded defects. They are not outputs from named commercial AI models.
- A small benchmark can be overfit. Add independent tasks and holdout cases before using results for consequential model selection.
- The local runner is for trusted code only. Use Docker for untrusted candidate code, and review your Docker daemon and host configuration before execution.
