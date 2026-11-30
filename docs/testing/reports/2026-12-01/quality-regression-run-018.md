# Test run record: quality-regression-run-018

- Test IDs: T-DET-01, T-STATE-01, T-CONTRACT-01, T-LECTURE-01, T-LEGACY-01, T-SMOKE-01.
- Objective: Verify the final detector including EWMA, state graph, typed contracts, lecture exercises, and retained tests; produce JUnit and coverage artifacts.
- Expected result: Ruff/mypy/Bandit pass; available tests pass; PostgreSQL-dependent integration tests are reported as skips; core branch coverage is measured.
- Preconditions: Python 3.12.10; declared test and API dependencies installed in ignored `.deps`; no PostgreSQL/Redis/Docker service.
- Inputs: full pytest collection; smoke/regression-subset marker selection.
- Procedure: run Ruff, mypy, Bandit, full pytest with branch coverage/JUnit XML, and the marked fast subset.
- Actual result: Ruff PASS; mypy PASS; Bandit PASS; full suite 57 passed, 7 skipped, 0 failed; smoke subset 2 passed, 62 deselected. Core coverage 91/91 statements and 12/12 branches (100% each).
- Verdict: PASS for executed tests. Seven database-dependent tests are skipped because PostgreSQL is unavailable; service integration remains NOT_RUN.
- Raw artifacts: `final-quality-run-018.txt`, `junit-run-018.xml`, `coverage-run-018.xml`.
