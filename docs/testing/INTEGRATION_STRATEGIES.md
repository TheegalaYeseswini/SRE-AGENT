# Integration strategies and test doubles

| Strategy | Order | Doubles | Early defect visibility | Trade-off |
|---|---|---|---|---|
| Bottom-up | telemetry/database adapters -> detector -> worker/API | Explicit test drivers invoke lower modules and supply observations | Low-level interface, persistence, schema errors | User workflows appear late |
| Top-down | dashboard/API -> orchestration -> adapters | Explicit stubs for DB, telemetry, and Redis | API, workflow, visible contract errors | Lower-level defects may appear late |

## Driver and stub inventory

| ID | Kind | Boundary | Status |
|---|---|---|---|
| DRV-DET-01 | Driver | Timestamped detector samples | Exists in detector tests |
| DRV-DB-01 | Driver | DB operations and persisted state | NOT_RUN; DB adapter absent |
| STB-API-01 | Stub | Incident/approval API for dashboard | NOT_RUN; endpoint contract only |

Stubs let top-down callers progress while lower services are absent, but may conceal their defects. Drivers exercise lower layers early, but may miss orchestration mismatches. Interface faults are visible at the boundary under test; timing behavior must be exercised with the live components.

Required live paths: detector->PostgreSQL, API->PostgreSQL, transactional outbox->Redis RQ->executor, context builder->Prometheus/Loki, dashboard->API. Live Postgres/Redis/Docker tests are NOT_RUN because those services are unavailable. Model-backed diagnosis integration and its timeout/malformed-output stubs are deferred; rule diagnosis is the active path.
