# Review fixes (post Week 1-5 review)

| # | Problem found | Fix | Where |
|---|---|---|---|
| 1 | "ML accuracy 1.0" came from a hand-coded alignment rule and in-sample scoring | Renamed to `action_matches_observed_evidence`, derived from `addresses_evidence` in the tool registry (no injected fault, no outcome). Metrics now out-of-fold, plus leave-one-scenario-out, an ablation without the feature, and labelled in-sample numbers | `week4_5.py` |
| 2 | Recovery verification invented latencies/status codes and MTTR | 20 real HTTP probes + `/health`; `inconclusive` if unreachable; MTTR measured from incident creation. Scenario injection also sends real requests instead of fake samples | `week4_5.py` |
| 3 | A remediation could be executed repeatedly (duplicate training rows); a blocked override rewrote the stored action | Atomic claim (`awaiting_execution` -> `executing`), 409 on re-execute; blocked/rejected attempts are audit-only | `week4_5.py` |
| 4 | Approval gate defaulted to approved | `approve_human_gate` defaults to `false`; the UI button sends `true` explicitly | `week4_5.py`, `week2.js` |
| 5 | Week 3 dashboard missing | `sre-agent-week3.json` added (Loki label `service="sre-agent-api"`, matching what the app pushes) | `grafana/dashboards/` |
| - | Baseline polluted by forced-wrong exploration runs | Exploration logged as `policy_mode="exploration"`, excluded from baseline | `week4_5.py` |
| - | Blocked R3 attempts were labelled "failure" training rows | Now `not_executed`, never used for training | `week4_5.py` |
| - | Model "persisted" to /tmp pickle but never reloaded | JSON coefficients in Postgres, restored at startup | `week4_5.py` |
| - | CORS `"*"`, Gemini key in URL, unhealthy container during faults, unused imports | Removed `"*"`, key sent in `x-goog-api-key` header, healthcheck uses `/metrics`, imports cleaned | `app.py`, `week3.py`, `docker-compose.yml` |
| - | No tests | `tests/` (8 integration tests): `pip install -r requirements-dev.txt && pytest tests` with Postgres + Redis running | `tests/` |

## Still true (be upfront about it in your report)
- Faults and log lines are scripted, so diagnosis is easier than on real logs.
- With the evidence-match feature the model is perfect; without it a linear model is worse than chance on this small dataset. Naive and ML baselines both succeed ~100%, so Week 5 shows no measurable gain here.
- Docker Compose, Prometheus, Grafana and live Gemini were not run in this review environment (API, Postgres, Redis, tests were).
