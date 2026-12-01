# Non-LLM calibration validation — run 035

- Date: 2026-12-01
- Objective: Validate the new Beta-prior success estimate, Brier score, and demo Compose/Prometheus configuration after deferring model-specific runtime work.
- Preconditions: Python 3.12.10; repository-local ignored `.deps` dependency directory; no Docker/PostgreSQL/Redis services.
- Inputs: `tests/unit/test_calibration.py`, `tests/unit/test_demo_service_configuration.py`, Ruff, mypy, Bandit.
- Procedure: `python -m pytest tests/unit/test_calibration.py tests/unit/test_demo_service_configuration.py -q`; `python -m ruff check sre_agent demo-services scripts tests/unit/test_calibration.py`; `python -m mypy sre_agent tests/lecture_exercises`; `python -m bandit -q -r sre_agent demo-services scripts`; `git diff --check`.
- Actual result: pytest **12 passed** in 0.57s; Ruff passed; mypy passed (16 source files); Bandit passed; `git diff --check` passed (Git emitted line-ending normalization warnings only).
- Verdict: **PASS** for this focused run.

Separate attempt: `tests/unit/test_demo_service_api.py` stalled at its first `TestClient` request beyond 30 seconds and was interrupted. It is excluded from the pass count. Root cause is not yet determined; investigate before treating demo API unit tests as validated. Full Compose integration is **NOT_RUN** because Docker and backing services are unavailable.
