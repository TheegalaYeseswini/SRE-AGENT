# Loop and path testing

## Why test loops?

Loop faults often occur at zero iterations, the first iteration, the last boundary, and repeated iterations. These cases expose skipped initialization, off-by-one conditions, stale state, and incorrect accumulation. For repeat-until loops, test the body executes at least once even if the stop condition is initially true.

## SRE core loop cases

| Shape | 0 iterations | 1 iteration | More than 1 | Evidence |
|---|---|---|---|---|
| Simple iteration over rolling window | empty snapshot | one-element snapshot | exact-capacity and wraparound | `test_window_empty_partial_full_and_wraparound` |
| Concatenated sample passes (mean and variance) | empty cold start | one sample | two+ samples | detector tests |
| Nested loops | Not present in current core | Not applicable | Not applicable | Reassess when integrations add nested iteration |
| Unstructured loop | Not present in current core | Not applicable | Not applicable | No unstructured control flow is intentionally used |

## Core execution paths

1. Detector: cold-start breach / no breach; rolling z-score breach / static-only breach / no breach; consecutive count below k / at k; invalid configuration.
2. State transition: allowed edge / invalid edge; approved path / rejected then closed / rejected then re-diagnosed / expired and closed.

The 200-iteration branch upper bound is calculated by `path_upper_bound` and tested using exact integer arithmetic. Enumerating all paths is impractical; targeted representative path testing is used.
