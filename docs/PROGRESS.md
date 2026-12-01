# Progress

Branch: `feature/testing-aligned-build` from `main` @ `a16e5cc`.

| Step | State | Notes |
|---|---|---|
| W0 inspect, branch, baseline, audit | Complete | Audit and baseline logs committed first. Baseline dependency issue ANOM-001 and Docker limitation ANOM-002 documented. |
| W1 testing docs, contracts, CI skeleton | Substantially complete | SRS, test plan, traceability, testing docs, schemas, ADRs, Mermaid models, ordered static CI, Postgres/Redis CI job, install script. Playwright/Newman/performance CI remain. |
| W2 Phase 1 pipeline and unit tests | Partial | Detector, rule diagnosis, closed remediation candidate validation, PostgreSQL incident API/audit, dashboard, three demo services, four authenticated injectors, Prometheus scrape config, Loki structured logs, and cAdvisor service definition. Detection-to-incident wiring, Docker executor/dispatch, and recovery verification remain. |
| W3 integration drivers and stubs | Partial | API round-trip/rejection/concurrent approval/audit tests authored for PostgreSQL CI; injector boundaries and Compose/Prometheus contracts tested locally. Live DB/service integration NOT_RUN because Docker/PostgreSQL are absent. Detector/DB drivers and top-down stubs remain; LLM stubs are deferred. |
| W4 functional, e2e, performance, acceptance, install | Partial | Acceptance plan, install script, four injector scripts, and detector microbenchmark exist. Compose E2E, Playwright, Newman, real fault recovery, and full load runs NOT_RUN. |
| W5 deterministic outcome calibration | Partial / active | LLM training and inference are deferred per user request; ADR-003 now leaves only a future outline. Beta-prior success prediction and Brier scoring are implemented as pure logic; durable outcome persistence and recalibration remain. |
| W6 regression and fault simulation | Partial | Full retained regression and marked smoke subset run. Concurrency/fault simulations are not implemented. |
| W7 AI-authored tests and final reports | Partial | Prompt patterns, review log, reports, Python and frontend static checks executed. Human AI-test review remains blank; model evaluation is deferred with LLM runtime. |

Phase 3 (unapproved autonomous execution, Kubernetes, distributed tracing) will not be started.

Latest full regression evidence: run 034 = 91 passed, 11 skipped, 0 failed. On 2026-12-01, the new Beta calibration unit tests passed 9/9 and demo-service configuration tests passed 3/3. Demo API tests hung at the first TestClient request in the current environment; they are not counted as passing, and the earlier run-034 result predates the newest calibration changes. Ruff, mypy, and Bandit pass on current Python sources. Core coverage previously measured 71.79% statements / 65.38% branches. Model runtime is deferred by user scope; durable calibration, execution, and verification remain active work. Docker/PostgreSQL system runs remain NOT_RUN.
