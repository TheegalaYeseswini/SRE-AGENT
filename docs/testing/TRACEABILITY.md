# Requirements traceability

Verdicts reflect the current branch at 2026-12-01. Planned tests are marked `NOT_RUN`; this table is updated as evidence is collected.

| Requirement | Requirement statement | Test ID / file | Verdict |
|---|---|---|---|
| FR-1 | Observe services and expose metrics/log evidence | T-OBS-01 `tests/integration/test_observability.py` | NOT_RUN |
| FR-2 | Detect sustained anomalies with z-score, EWMA, cold-start thresholds, k=3, std floor | T-DET-01 `tests/unit/test_detector.py` | PASS (see dated core report) |
| FR-3 | Diagnose within closed fault catalogue; fallback on model failure | T-DIA-01 `tests/unit/test_diagnosis.py` | NOT_RUN |
| FR-4 | Propose only allow-listed idempotent remediations | T-REM-01 `tests/unit/test_remediation.py` | NOT_RUN |
| FR-5 | Predict and persist predicted versus actual outcomes | T-LEARN-01 `tests/unit/test_prediction.py` | NOT_RUN |
| FR-6 | Require human approval before execution | T-APR-01 `tests/unit/test_approval.py` | NOT_RUN |
| FR-7 | Verify recovery and audit state transitions | T-STATE-01 `tests/unit/test_state_machine.py` | PASS for pure transition table; integration NOT_RUN |
| FR-8 | Dashboard reads incident data through API | T-UI-01 `tests/e2e/test_dashboard.spec.ts` | NOT_RUN |
| FR-9 | Store experience and report Brier score | T-EXP-01 `tests/unit/test_prediction.py` | NOT_RUN |
| FR-10 | Inject all four catalogue faults repeatably | T-INJ-01 `tests/functional/test_failure_catalogue.py` | NOT_RUN |
| NFR-1 | Detection <2 minutes | T-PERF-DET `tests/performance/test_detection.py` | NOT_RUN |
| NFR-2 | Diagnosis <5 minutes | T-PERF-DIA `tests/performance/test_diagnosis.py` | NOT_RUN |
| NFR-3 | Dashboard render about 3 seconds | T-PERF-UI `tests/performance/test_dashboard.py` | NOT_RUN |
| NFR-4 | Monitoring uptime ≥99% during demo | T-UPTIME `tests/performance/test_uptime.py` | NOT_RUN |
| NFR-5 | Zero unapproved actions; 5 concurrent incidents | T-SAFE-01, T-LOAD-01 `tests/realtime/` | NOT_RUN |
| NFR-6 | ≥80% diagnosis accuracy over ≥50 injected incidents | T-GOLD-01 `tests/ai_system/` | NOT_RUN |
| UC-1 | Review incident and diagnosis | T-UC-1 `tests/functional/test_incident_review.py` | NOT_RUN |
| UC-2 | Approve or reject recommendation | T-UC-2 `tests/functional/test_approval_workflow.py` | NOT_RUN |
| UC-3 | Verify outcome and record learning experience | T-UC-3 `tests/e2e/test_incident_lifecycle.py` | NOT_RUN |

## Reverse index

Each identifier above is the reverse mapping from a requirement or use case to its concrete test. A row remains `NOT_RUN` until the named test exists, executes, and has a dated report entry. T-DET-01 is implemented in this branch's initial core slice; later implementation will change its verdict only after execution.
