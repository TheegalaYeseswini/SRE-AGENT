# Inspection checklist

## Walk-through record (informal)

| Artifact | Topics | Outcome | Human reviewer | Sign-off |
|---|---|---|---|---|
| Executor | Allow-list, intent before action, idempotency, verification, recovery | NOT_RUN: executor implementation pending | BLANK | BLANK |
| Approval gate | Atomic claim, approval record, expiry, duplicate requests | NOT_RUN: gate implementation pending | BLANK | BLANK |
| State machine | Allowed edges, append-only audit, terminal states | Core table exists; review pending | BLANK | BLANK |

## Code-inspection record (formal)

| Artifact | Review checks | Defects / follow-up | Human reviewer | Sign-off |
|---|---|---|---|---|
| Executor | Threat boundaries, Docker socket scope, transaction ordering, race safety | Implementation pending | BLANK | BLANK |
| Approval gate | Authorization, state compare-and-swap, double approval, timeout | Implementation pending | BLANK | BLANK |
| State machine | Completeness, invalid-edge rejection, audit atomicity | Table unit tests required | BLANK | BLANK |

## Inspection checklist

- Requirement and contract referenced; data shape and units are explicit.
- Error, empty, malformed, boundary, timeout, and concurrency paths reviewed.
- No secrets, raw prompt trust, unrestricted command execution, or unsafe action path.
- Transactions and audit ordering preserve safety invariants.
- Test evidence is linked; unresolved findings have anomaly IDs.
- Human sign-off is blank until a human reviewer completes the inspection.
