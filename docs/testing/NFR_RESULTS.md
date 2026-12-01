# NFR measurement status

| Requirement | Target | Measured result | N / verdict |
|---|---|---|---|
| NFR-1 Detection | <120s end-to-end | Not measured end-to-end. Local detector microbenchmark: 2,000 observations, median 14.742 ms, p95 17.628 ms, max 17.911 ms. | N=20 microbenchmark runs; NOT an NFR pass |
| NFR-2 Diagnosis | <300s | Deterministic diagnosis is implemented; timed operational measurement requires live demo services. | N=0, NOT_RUN |
| NFR-3 Dashboard | ~3s render | TypeScript, ESLint, and Vite production build pass; no browser render timing. | N=0 timing samples, NOT_RUN |
| NFR-4 Monitoring uptime | ≥99% demo window | No demo stack run; Docker absent. | N=0, NOT_RUN |
| NFR-5 Safety / concurrency | zero unapproved actions; 5 concurrent incidents | Approval intent is atomic; outcome recording requires worker token, existing approval, and `Executing` state. Docker executor is not implemented and PostgreSQL concurrency/lifecycle tests did not run locally. | N=0 for executed actions/load, NOT_RUN |
| NFR-6 Diagnosis accuracy | ≥80% over ≥50 injected incidents | Deterministic path exists; a 50-incident labeled evaluation has not been executed. Optional model diagnosis is deferred. | N=0, NOT_RUN |

Local performance data is from a synthetic detector-only microbenchmark. It does not measure collection, network, persistence, diagnosis, or end-to-end incident time. Evaluation of injected faults will not prove reliability for arbitrary real incidents.
