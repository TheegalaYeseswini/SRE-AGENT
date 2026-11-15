# Outcome-Calibrated Autonomous AI SRE Agent

This repository is being built week by week as both a project and a learning exercise. The current implementation covers the Week 1 sample service and Week 2 observability foundation.

## Read these first

1. [`SRE-Agent-Plan-With-Learning.md`](SRE-Agent-Plan-With-Learning.md) — the eight-week project and learning plan.
2. [`PROJECT-FOUNDATION.md`](PROJECT-FOUNDATION.md) — the shared incident flow, scenario drafts, healthy-state checks, and action-risk levels.
3. [`week1-sample-app/README.md`](week1-sample-app/README.md) — how to run the local stack.
4. [`week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md`](week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md) — Week 1 deliverables and concepts.
5. [`week1-sample-app/docs/model-baseline.md`](week1-sample-app/docs/model-baseline.md) — the logistic-regression baseline and what data it needs.
6. [`week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md) — Prometheus, Grafana, fault injection, and the Week 2 walkthrough.

The diagnosis and experience contracts are in `week1-sample-app/schemas/`. Mock telemetry and an illustrative diagnosis are in `week1-sample-app/examples/`; the diagnosis prompt is in `week1-sample-app/prompts/`.

## Start the local project

In PowerShell:

```powershell
cd "D:\SRE Agent\week1-sample-app"
docker compose up --build -d
docker compose ps
```

Open the dashboard at `http://localhost:8080`, Prometheus at `http://localhost:9090`, and Grafana at `http://localhost:3000`. The local Grafana demo login is `admin` / `local_grafana_only`. These demo credentials and the API demo token are only for local learning; do not expose the stack to a network.

To stop the services while keeping database and monitoring data, run `docker compose down`. To remove the local data volumes as well, run `docker compose down -v`.

## Week 2 verification checklist

- [ ] `docker compose config` completes without errors.
- [ ] `docker compose ps` shows the API and database healthy and all services running.
- [ ] Prometheus lists `sre-agent-api` as an up target.
- [ ] Grafana opens the provisioned Week 2 dashboard.
- [ ] Inject one local fault, send a sample API request, observe the expected metric, then clear the fault.
- [ ] Confirm the injection and clear events appear in the dashboard event list.

When adding changes, review `git status`, commit the intended files, and push the commit so the team can review the same version.
