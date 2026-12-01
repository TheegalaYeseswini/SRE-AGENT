# Software Requirements Specification (SRS)

## Purpose and scope

The system observes demo services, detects catalogue incidents, diagnoses causes, proposes allow-listed remediations, requires human approval, verifies recovery, and stores predicted and actual outcomes for calibration. Evaluation uses injected failures and does not establish performance on arbitrary production faults.

## Functional requirements

| ID | Requirement |
|---|---|
| FR-1 | Collect service metrics and structured logs from the demo environment. |
| FR-2 | Detect anomalies using rolling z-score, EWMA, cold-start static limits, k=3 breaches, and a standard-deviation floor. |
| FR-3 | Diagnose only `cpu_spike`, `memory_leak_oom`, `db_pool_exhaustion`, or `service_crash` using the deterministic rule path. Optional LLM diagnosis is deferred and is not part of the current acceptance scope. |
| FR-4 | Recommend only idempotent `restart_service`, `scale_to_n`, or `set_config_and_recreate` actions. |
| FR-5 | Require human approval before any remediation can execute. |
| FR-6 | Verify recovery and persist audit/state history. |
| FR-7 | Store prediction and actual outcome and report Brier score for recalibration. |
| FR-8 | Expose incident, diagnosis, approval/rejection, and health API routes. |
| FR-9 | Display incidents, metrics, and approval controls in a dashboard that reads only the API. |
| FR-10 | Provide repeatable injectors and ground truth for the four closed catalogue failures. |

## Nonfunctional requirements

| ID | Target |
|---|---|
| NFR-1 | Detection latency <120 seconds. |
| NFR-2 | Diagnosis latency <300 seconds. |
| NFR-3 | Dashboard render approximately 3 seconds. |
| NFR-4 | Monitoring availability ≥99% over the demo window. |
| NFR-5 | Zero unapproved actions; handle five concurrent incidents. |
| NFR-6 | Diagnosis accuracy ≥80% over at least 50 injected incidents. |

## Use cases

- UC-1: SRE reviews an incident's evidence and diagnosis.
- UC-2: SRE approves or rejects a recommendation; rejection cannot execute it.
- UC-3: Agent verifies recovery and stores actual outcome for calibration.
- UC-4: Demo operator injects one of the four repeatable failure scenarios.
- UC-5: Dashboard user views incident status and metrics through the API.

Phase 3 autonomous execution without approval, Kubernetes, and distributed tracing are out of scope.

## Deferred future outline: optional LLM diagnosis

No LLM runtime, model, prompt, or training work is included in this build. A future implementation would sit behind a diagnosis interface, accept only the incident context, validate a catalogue-constrained schema and grounded evidence, enforce a timeout, fall back to the deterministic rules, and be evaluated on a separately approved golden dataset. This outline does not constitute implemented behavior.
