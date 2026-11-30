# Test run record: quality-regression-run-015

- Test IDs: T-DET-01, T-STATE-01, T-CONTRACT-01, T-LECTURE-01, T-LEGACY-01.
- Objective: Produce machine-readable JUnit and coverage artifacts for the full available regression run.
- Expected result: Available tests pass; PostgreSQL-dependent tests identify their skips; statement and branch coverage are reported.
- Preconditions: Python 3.12.10; Python test/API dependencies installed in ignored `.deps`; no PostgreSQL service available.
- Inputs: root test suite and the retained Week 1–7 tests.
- Procedure: run `pytest -q --junitxml ... --cov=sre_agent --cov-branch` and write XML outputs into this dated directory.
- Actual result: 57 passed, 7 skipped, 0 failed. Core coverage: 91 statements, 12 branches, 100% statement and branch coverage.
- Verdict: PASS for executed tests; DB integration items BLOCKED by unavailable PostgreSQL.
- Artifacts: `junit-run-015.xml`, `coverage-run-015.xml`, `junit-coverage-run-015.txt`.
