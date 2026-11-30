# Fault handling

| Hierarchy | Repository mechanism | Evidence / status |
|---|---|---|
| Fault avoidance | Mermaid models, ADRs, layered modules, static/type/security gates, inspections, branch and atomic commit discipline | Docs and CI foundation; inspection sign-offs intentionally blank |
| Fault tolerance | Transactional intent-before-execute and outcome commit; rule-based diagnosis as modular redundancy; reconciliation for stuck `Executing` | Planned target behavior; live DB transaction tests not run |
| Fault detection | Unit, integration, system tests; correctness and performance debugging | Baseline collection defect ANOM-001 recorded. Profiling example: `tests/performance/profile_detector.py` measures detector processing at runtime; numerical results are NOT_RUN until measured, so no fix or finding is claimed yet. |

Correctness debugging locates the logic error behind a failed assertion, fixes it, and retains an anomaly-linked regression. Performance debugging profiles representative work, reports measured costs, then targets the demonstrated bottleneck. No benchmark values are asserted without execution evidence.
