# Requirements traceability

Verdicts reflect the current branch at 2026-12-01. Planned tests are marked `NOT_RUN`; this table is updated as evidence is collected.

| Requirement | Requirement statement | Test ID / file | Verdict |
|---|---|---|---|
| FR-1 | Observe services and expose metrics/log evidence | T-OBS-01 `tests/unit/test_demo_service_configuration.py`, `demo-services/app.py` | PASS (exporter/config checks); live Prometheus/Loki/cAdvisor collection NOT_RUN |
| FR-2 | Detect sustained anomalies with z-score, EWMA, cold-start thresholds, k=3, std floor | T-DET-01 `tests/unit/test_detector.py` | PASS (see dated core report) |
| FR-3 | Diagnose within the closed fault catalogue using deterministic rules | T-DIA-01 `tests/unit/test_diagnosis.py` | PASS (rule-based diagnosis cases); optional model adapter deferred |
| FR-4 | Propose only allow-listed idempotent remediations | T-REM-01 `tests/unit/test_remediation.py` | PASS (candidate allow-list and bounds); executor NOT_RUN |
| FR-5 | Require human approval before execution | T-APR-01 `tests/integration/test_target_incident_api.py` | NOT_RUN (PostgreSQL approval and race checks require Docker/DB) |
| FR-6 | Verify recovery and audit state transitions | T-STATE-01 `tests/unit/test_state_machine.py` | PASS for pure transition table; persistence NOT_RUN |
| FR-7 | Persist verified actual outcomes, update Beta estimates, and report Brier score | T-LEARN-01 `tests/integration/test_target_incident_api.py`, `tests/unit/test_contracts.py`, `contracts/outcome.schema.json` | Unit/schema PASS (run 042); PostgreSQL lifecycle NOT_RUN locally |
| FR-8 | Expose incident, diagnosis, approval/reject, and health API routes | T-API-01 `tests/unit/test_target_api_contract.py` | PASS (OpenAPI routes and request validation); database workflow NOT_RUN |
| FR-9 | Dashboard reads incidents through API and shows controls | T-UI-01 `dashboard/src/main.tsx`, `dashboard/src/api.ts` | ESLint/tsc/build PASS (run 026); browser E2E NOT_RUN |
| FR-10 | Inject all four catalogue faults repeatably | T-INJ-01 `scripts/inject_failure.py`, `tests/unit/test_demo_service_api.py`, `tests/unit/test_demo_service_configuration.py` | PASS (closed labels, request validation, auth and config); real fault/recovery behavior NOT_RUN |
| NFR-1 | Detection <2 minutes | T-PERF-DET `tests/performance/test_detection.py` | NOT_RUN |
| NFR-2 | Diagnosis <5 minutes | T-PERF-DIA `tests/performance/test_diagnosis.py` | NOT_RUN |
| NFR-3 | Dashboard render about 3 seconds | T-PERF-UI `tests/performance/test_dashboard.py` | NOT_RUN |
| NFR-4 | Monitoring uptime ≥99% during demo | T-UPTIME `tests/performance/test_uptime.py` | NOT_RUN |
| NFR-5 | Zero unapproved actions; 5 concurrent incidents | T-SAFE-01, T-LOAD-01 `tests/realtime/` | NOT_RUN |
| NFR-6 | ≥80% diagnosis accuracy over ≥50 injected incidents | T-GOLD-01 `tests/ai_system/` | NOT_RUN |
| UC-1 | Review incident and diagnosis | T-UC-1 `tests/functional/test_incident_review.py` | NOT_RUN |
| UC-2 | Approve or reject recommendation | T-UC-2 `tests/integration/test_target_incident_api.py` | NOT_RUN (database workflow unavailable locally) |
| UC-3 | Verify outcome and record learning experience | T-UC-3 `tests/e2e/test_incident_lifecycle.py` | NOT_RUN |
| UC-4 | Demo operator injects one of four failures | T-UC-4 `tests/functional/test_failure_catalogue.py` | NOT_RUN |
| UC-5 | Dashboard user views status and metrics through API | T-UC-5 `tests/e2e/test_dashboard.spec.ts` | NOT_RUN |
| LEC-1 | FindMean positive-only and zero-positive branches | T-LEC-1 `tests/lecture_exercises/test_find_mean.py` | PASS |
| LEC-2 | Discount categories and boundaries | T-LEC-2 `tests/lecture_exercises/test_calculate_discount.py` | PASS; rate assumption needs human review |

## Reverse index

Each identifier above is the reverse mapping from a requirement or use case to its concrete test. A row remains `NOT_RUN` until the named test exists and executes with a dated report entry. Existing tests of the pure detector and state transition table do not prove full integration behavior.
