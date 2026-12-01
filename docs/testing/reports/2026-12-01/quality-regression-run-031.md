# Full regression and coverage run 031

- **Test ID:** T-REG-001 plus T-INJ-01 and T-OBS-01
- **Objective:** Run the full local regression suite after adding the demo services, injector request checks, and observability configuration.
- **Expected result:** All host-runnable tests pass; missing-service cases skip with reasons; raw output and coverage are captured.
- **Preconditions:** Python 3.12.10 and dependencies under ignored `.deps`; no PostgreSQL, Redis, or Docker engine available. Run outside the sandbox because Windows asyncio sockets are denied there.
- **Inputs:** Current feature-branch working tree, including the uncommitted demo-service slice.
- **Procedure:** `python -m pytest --cov=sre_agent --cov=sre_agent_demo_service --cov-branch --cov-report=term-missing --cov-report=xml:docs/testing/reports/2026-12-01/coverage-run-031.xml --junitxml=docs/testing/reports/2026-12-01/junit-run-031.xml -q`.
- **Actual result:** 90 passed, 11 skipped, 0 failed in 41.47 s. All 11 skips are PostgreSQL dependent (4 target API integration cases and 7 existing course API cases).
- **Coverage:** Core `sre_agent` package: 229/319 statements = 71.79%; 51/78 branch outcomes = 65.38%. Detector, diagnosis, catalogue, contracts, and state machine have 100% statement/branch coverage. Remediation is 40/44 statements = 90.91%; target API is 58/144 = 40.28%. Demo service is 54/170 statements = 31.76% and 1/40 branches = 2.5%, because only authentication, invalid request, metric export, and configuration paths were exercised. Combined line coverage is 283/489 = 57.87%; combined branch coverage is 52/118 = 44.07%. Docker paths remain untested.
- **Verdict:** PASS for locally runnable regression; database and Compose system behavior NOT_RUN.
- **Evidence:** `full-regression-run-031.txt`, `junit-run-031.xml`, `coverage-run-031.xml`.
