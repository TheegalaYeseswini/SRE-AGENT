# Quality regression run 022

- **Test IDs:** T-REG-001 (full suite), T-CFG-ANOM-007 (Compose dashboard image mount)
- **Objective:** Run the available repository regression suite with branch coverage, JUnit output, and static checks.
- **Expected result:** No test failures; service dependent cases skip with explicit reasons; static gates pass.
- **Preconditions:** Python 3.12.10; local ignored `.deps`; no PostgreSQL, Redis, or Docker engine available. FastAPI TestClient required execution outside the sandbox due Windows socket-pair restrictions.
- **Inputs:** Repository test suite and current branch source.
- **Procedure:** `python -m pytest --cov=sre_agent --cov-branch --cov-report=term-missing --cov-report=xml:docs/testing/reports/2026-12-01/coverage-run-022.xml --junitxml=docs/testing/reports/2026-12-01/junit-run-022.xml -q`; then Ruff, mypy, Bandit.
- **Actual result:** 83 passed, 11 skipped, 0 failed. All four Postgres integration tests skipped because PostgreSQL was unavailable. Statement coverage 71% total for `sre_agent`; branch arcs 73/78 = 93.6% (coverage.py summary reports 5 partial branches). Target API handler coverage 36% because its database paths were not exercised; remediation coverage 88%, with lines 54, 57, and 61–63 uncovered. Detector, diagnosis, contracts, and state machine were 100% statement/branch.
- **Static gates:** Ruff PASS; mypy PASS; Bandit PASS (run 023).
- **Verdict:** PASS for available local tests; system and database behavior remain NOT_RUN.
- **Evidence:** `full-regression-run-022.txt`, `junit-run-022.xml`, `coverage-run-022.xml`, `static-run-023.txt`.
