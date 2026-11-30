# Progress

Branch: `feature/testing-aligned-build` from `main` @ `a16e5cc`.

| Step | State | Notes |
|---|---|---|
| W0 inspect, branch, baseline, audit | Complete | Audit and baseline logs committed first. Baseline dependency issue ANOM-001 and Docker limitation ANOM-002 documented. |
| W1 testing docs, contracts, CI skeleton | Substantially complete | SRS, test plan, traceability, testing docs, schemas, ADRs, Mermaid models, ordered static CI, Postgres/Redis CI job, install script. Playwright/Newman/performance CI remain. |
| W2 Phase 1 pipeline and unit tests | Partial | Detector, state table, diagnosis catalogue/rules, closed remediation candidate validation, PostgreSQL incident API with append-only transition audit, dashboard image/API polling, lecture tests. Missing service stack, Docker executor/dispatch, verification, injectors, full observability. |
| W3 integration drivers and stubs | Partial | API round-trip/rejection/concurrent approval/audit tests added for PostgreSQL CI; local live integration NOT_RUN because services are absent. Detector/DB and queue/LLM drivers and top-down stubs remain. |
| W4 functional, e2e, performance, acceptance, install | Partial | Acceptance plan, install script, and detector microbenchmark exist. Compose E2E, Playwright, Newman, full load runs NOT_RUN. |
| W5 Phase 2 LLM and calibration | Not started | ADR selects Qwen 2.5 1.5B as target. No diagnosis client, 50-incident dataset, Beta predictor, or Brier loop. Ollama absent. |
| W6 regression and fault simulation | Partial | Full retained regression and marked smoke subset run. Concurrency/fault simulations are not implemented. |
| W7 AI-authored tests and final reports | Partial | Prompt patterns, review log, reports, Python and frontend static checks executed. Human AI-test review remains blank; 50-case LLM evaluation not run. |

Phase 3 (unapproved autonomous execution, Kubernetes, distributed tracing) will not be started.

Latest evidence (2026-12-01): run 022 full regression = 83 passed, 11 skipped, 0 failed; run 024 fast subset = 3 passed, 91 deselected. Python Ruff, mypy, and Bandit all pass in run 023. Frontend ESLint, TypeScript, and production build pass in runs 025 and 026. Branch coverage report 022 gives 71% total statements (API handlers 36%; DB-dependent API paths remain untested) and 73/78 branch arcs. PostgreSQL integrations, Compose install, and end-to-end runs remain NOT_RUN because PostgreSQL/Docker are unavailable. Resume by running the API integration job in CI, then implement Phase 1 executor/worker, verification, failure injectors, and observability. Never start Phase 3.
