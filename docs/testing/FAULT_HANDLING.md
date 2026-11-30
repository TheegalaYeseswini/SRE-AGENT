# Fault handling

| Hierarchy | Repository mechanism | Evidence / status |
|---|---|---|
| Fault avoidance | Mermaid models, ADRs, layered modules, static/type/security gates, inspections, branch and atomic commit discipline | Docs and CI foundation; inspection sign-offs intentionally blank |
| Fault tolerance | Transactional intent-before-execute and outcome commit; rule-based diagnosis as modular redundancy; reconciliation for stuck `Executing` | Planned target behavior; live DB transaction tests not run |
| Fault detection | Unit, integration, system tests; correctness and performance debugging | Baseline collection defect ANOM-001 recorded. Detector profile over 20 runs of 2,000 samples: median 20.920 ms, p95 27.507 ms, max 29.225 ms before; final median 14.742 ms, p95 17.628 ms, max 17.911 ms. One cProfile workload fell from 0.089 s to 0.047 s and calls from 65,780 to 23,994. See runs 008 and 012. |

Correctness debugging locates the logic error behind a failed assertion, fixes it, and retains an anomaly-linked regression. Performance debugging profiled the detector, found repeated rolling-window passes in its per-sample hot path, and replaced them with one-pass Welford variance (ANOM-005). This local microbenchmark is not an end-to-end detection NFR measurement.
