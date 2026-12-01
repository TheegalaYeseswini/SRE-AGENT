# Demo-service boundary and configuration run 030

- **Test IDs:** T-INJ-01, T-OBS-01, T-CFG-ANOM-007
- **Objective:** Verify the injector's closed labels, authentication and request bounds; verify metric names, Compose services, and Prometheus scrape targets.
- **Expected result:** Only catalogue faults are accepted; unauthorized/out-of-bounds requests are rejected; all three demo services and cAdvisor are configured for scraping.
- **Preconditions:** Python 3.12.10 and test dependencies in local `.deps`; PostgreSQL, Redis, and Docker are unavailable.
- **Inputs:** `demo-services/app.py`, `scripts/inject_failure.py`, Compose and Prometheus YAML, root-cause catalogue.
- **Procedure:** Run the focused pytest modules with JUnit XML; then run Ruff, mypy, and Bandit on the changed Python modules.
- **Actual result:** 8 passed, 0 failed. Ruff, mypy, and Bandit passed. The test validates endpoint authentication and request validation but does not start actual background fault jobs.
- **Verdict:** PASS for configuration and request boundaries; real service, Prometheus, Loki, cAdvisor and fault behavior are NOT_RUN.
- **Evidence:** `demo-services-run-030.txt`, `junit-run-030.xml`.
