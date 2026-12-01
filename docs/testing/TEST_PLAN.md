# Test plan

## Requirements baseline

Testing traces to the target requirements listed in `TRACEABILITY.md`. Current scope is deterministic diagnosis, safety and detection, plus outcome calibration without a model runtime. Optional LLM diagnosis is deferred; Phase 3 remains explicitly out of scope.

## Levels, owners, and checkpoints

| Level / checkpoint | Objective | Owner | Entry criteria | Exit criteria |
|---|---|---|---|---|
| Unit / week 3 | Verify detector, state, schemas, and lecture exercises | Developers M1–M4 | Static gates pass | All core branches exercised; failures fixed or logged |
| Component / week 5 | Verify each service with dependency contracts | Module owner M1–M5 | Unit suite passes | Component API and failure behavior pass |
| Integration / week 7 | Exercise DB, queue, telemetry, API, and UI boundaries | M1–M5 | Component interfaces versioned | Drivers and stubs pass; live services reported separately |
| System / week 9 | Validate full injected incident flows | M1–M5 | Compose health checks pass | Four scenarios either pass or are explicitly blocked |
| Performance / week 11 | Measure NFRs and concurrent incidents | M1–M5 | Stable demo environment | N, median, p95, max reported against each target |
| Acceptance / week 13 | Run scripted professor demo | Client/professor at demo | Demo install succeeds | Every acceptance criterion recorded |
| Installation / week 15 | Verify fresh checkout quickstart | M1 | Clean environment | Health within timeout and README steps pass |
| Regression / each checkpoint | Catch regressions by risk-selected subset and full suite | Developers | Static gates pass | Subset per push; full suite before checkpoints |

The eight-week build plan maps weeks 1–2 to Phase 1 foundations, weeks 3–4 to integration/system, weeks 5–6 to Phase 2, and weeks 7–8 to regression, evaluation, and demo readiness.

## Facilities and tools

Python/pytest, coverage.py, Ruff, mypy, Bandit, JSON Schema validation, Node/ESLint/TypeScript, Playwright, Newman, Docker Compose, PostgreSQL, Redis, Prometheus, Loki, and browser-based demo facilities. The baseline machine lacks Docker, PostgreSQL, and Redis; live tests require those facilities and must be marked `NOT_RUN` here. No model runtime is required by the current scope.

## Quantitative completion criteria

- Unit and component suite: all tests pass; core statement coverage target ≥85%, branch coverage ≥75%.
- Integration and contract suite: all interfaces tested for valid and malformed shapes; external-service tests run against real services in the supported environment.
- System/acceptance: four failure catalogue flows, zero unapproved execution, five concurrent incidents.
- Performance: ≥20 repetitions where feasible; median, p95, and max; compare with detection <120s, diagnosis <300s, dashboard render ~3s, uptime ≥99% over demo, 5 concurrent incidents.
- Diagnosis accuracy: ≥80% over ≥50 injected incidents; results must identify sample size and environment.
- No critical unresolved anomalies; every fixed defect has an anomaly-linked regression test.
