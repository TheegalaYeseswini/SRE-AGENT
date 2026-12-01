# AI test review log

AI proposes, engineers dispose. Human review and sign-off are required before generated tests are accepted. The supplied lecture PDF contains no discount function or rates.

| Test case | Prompt pattern | Status | Rationale / traceability | Human reviewer / sign-off |
|---|---|---|---|---|
| AI-001: category A, price 100 | Effective structure | EDITED, pending human review | 20% is an explicit repository exercise assumption, not a lecture-sourced rule. T-LEC-2. | BLANK / BLANK |
| AI-002: category B, price 100 | Effective structure | EDITED, pending human review | 10% is an explicit repository exercise assumption, not a lecture-sourced rule. T-LEC-2. | BLANK / BLANK |
| AI-003: category C, price 100 | Effective structure | EDITED, pending human review | 5% is an explicit repository exercise assumption, not a lecture-sourced rule. T-LEC-2. | BLANK / BLANK |
| AI-004: category A, price 0 | Effective structure | EDITED, pending human review | Checks the zero-price boundary under the local rate assumption. T-LEC-2. | BLANK / BLANK |

## Counts

- Kept: 0
- Edited: 4
- Rejected: 0
- Hallucinated: 4 ungrounded exact-rate expectations identified, then edited to explicit local exercise assumptions
- Human-reviewed: 0
- Prompt patterns saved: effective structure, syntax, semantic; only the effective-structure pattern has generated cases in this run.
- AI-system/model diagnosis evaluation: deferred by scope; no model runtime is part of this build.
