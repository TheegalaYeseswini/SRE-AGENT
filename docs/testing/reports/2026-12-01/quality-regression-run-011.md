# Test run record: quality-regression-run-011

- Test IDs: T-DET-01, T-STATE-01, T-CONTRACT-01, T-LECTURE-01, T-LEGACY-01, T-SMOKE-01.
- Objective: Run static gates before dynamic tests and verify the complete available regression set.
- Expected result: Ruff, mypy, Bandit pass; available tests pass; unavailable PostgreSQL cases are identified as skips; statement/branch coverage reported.
- Preconditions: Python 3.12.10; `.deps` contains declared test and API dependencies. Docker, PostgreSQL, and Redis services are not running.
- Inputs: all root tests and existing week app tests; `smoke` and `regression_subset` marker selection.
- Procedure: run Ruff, mypy, Bandit, full pytest with branch coverage, then the marked fast subset.
- Actual result: Ruff PASS (0 findings); mypy PASS; Bandit PASS; full suite 57 passed, 7 skipped, 0 failed; smoke subset 2 passed, 62 deselected. Core coverage: 91 statements, 12 branches, 100% statement and branch coverage.
- Verdict: PASS for executed tests; database integration skips are BLOCKED by absent PostgreSQL.
- Raw output: `final-quality-run-011.txt`.
