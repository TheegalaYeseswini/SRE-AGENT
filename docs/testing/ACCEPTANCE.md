# Acceptance demo (planned)

1. Run `make demo` from a fresh checkout and confirm Compose health within 120 seconds.
2. Open the dashboard and confirm incidents load over the HTTP API.
3. Inject `cpu_spike`, `memory_leak_oom`, `db_pool_exhaustion`, and `service_crash`.
4. Reject one recommendation and verify no action executes; approve a separate recommendation and inspect its audit record.
5. Inspect recovery verification and predicted versus actual outcome storage; compare Brier score when Phase 2 is complete.

## Pass/fail criteria

- FR-2: each injected issue is detected within 120 seconds.
- FR-3: diagnosis is valid, catalogue-bounded, grounded, and available within 300 seconds.
- FR-6: rejection performs no remediation; no action runs without a matching approval record.
- FR-7/FR-9: state and actual result are persisted after verification.
- FR-8: dashboard uses API polling and has no direct DB access.
- NFR-5: five incidents can be active; zero unapproved executions.

The demo is not yet executable end-to-end: target Compose services, API approval routes, Docker executor, and failure injectors remain incomplete. Human demo record: reviewer BLANK; date BLANK; verdict BLANK.
