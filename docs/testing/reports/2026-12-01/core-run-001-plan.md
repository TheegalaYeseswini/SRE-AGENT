# Test run record: core-run-001

- Test ID: T-DET-01, T-STATE-01, T-LECTURE-01
- Objective: Execute the pure detector, state machine, and lecture exercises.
- Expected Result: all tests pass; detector and state core coverage recorded in branch mode.
- Preconditions: Python 3.12.10; tool wheels installed under ignored `.deps`; Docker and live services not required.
- Inputs: detector boundaries 2.99, 3.00, 3.01, zero-variance samples; allowed/illegal state edges; lecture exercise cases.
- Procedure: Ruff, mypy on core, Bandit on core, then pytest with `--cov-branch`.
- Actual Result: Ruff initially failed E501; mypy passed; Bandit passed; pytest passed 27 tests. Coverage: detector 100% statement, 100% branches; state machine 100% statement, 100% branches; combined core 100% statement and branch. The first detector run exposed ANOM-003; fixed and covered in same work cycle.
- Verdict: PASS after correction; raw output is in `core-static-unit-run-001.txt` (includes the initial Ruff failure and final pytest run).

Final regression follow-up: run 006 completed 55 passed and 7 skipped; smoke subset 2 passed, 60 deselected. See `quality-regression-run-006.txt`. Coverage remained 100% statement and branch for the implemented core.

## Anomaly form: ANOM-003

- Severity: MEDIUM
- Steps to reproduce: with k=3 and three consecutive values above the static threshold, run `RollingDetector.observe` three times.
- Evidence: first test run failed on the third sample after a two-sample zero-variance baseline.
- Root Cause: cold-start threshold was incorrectly disabled after two samples.
- Fix Commit: recorded in the following atomic core commit.
- Regression Test ID: T-DET-01, `tests/unit/test_detector.py::test_cold_start_requires_three_breaches`.
- Status: FIXED
