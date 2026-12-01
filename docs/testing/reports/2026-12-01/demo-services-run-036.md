# Demo services and calibration validation — run 036

- Date: 2026-12-01
- Objective: Validate direct request guards, injector catalogue/configuration, coverage summary, and model-free Beta/Brier calculations.
- Preconditions: Python 3.12.10 and ignored `.deps` packages. Tests use `.pytest-tmp` under the workspace because the sandbox temp directory is not writable. Docker is unavailable.
- Inputs: four unit-test modules; Ruff, mypy, Bandit.
- Procedure: `python -m pytest tests/unit/test_calibration.py tests/unit/test_demo_service_api.py tests/unit/test_demo_service_configuration.py tests/unit/test_coverage_summary.py -q --basetemp .pytest-tmp`; then Ruff, mypy, Bandit, and `git diff --check`.
- Actual result: **17 passed** in 1.66s; Ruff passed; mypy passed (16 source files); Bandit passed; diff check passed with Git line-ending normalization warnings.
- Verdict: **PASS** for the named checks. HTTP-level behavior and Compose-backed execution remain **NOT_RUN**.

## Anomaly linked

ANOM-011: direct invocation of the injector handler could pass an out-of-catalogue value because the former test relied solely on FastAPI's `Literal` validation. Added an explicit handler guard while preserving the `Literal` OpenAPI shape; regression test is `test_injector_rejects_out_of_catalogue_scenarios`.
