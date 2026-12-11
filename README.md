# Outcome-Calibrated Autonomous AI SRE Agent

This repository is being built week by week as both a project and a learning exercise. It now includes **Weeks 1–5** (service, observability, grounded diagnosis, safe remediation, and outcome prediction), **Week 6** experience retrieval/UCB action selection, and **Week 7** balanced policy comparison and held-out scenario evaluation.

## Read these first

1. [`SRE-Agent-Plan-With-Learning.md`](SRE-Agent-Plan-With-Learning.md) — the eight-week project and learning plan.
2. [`PROJECT-FOUNDATION.md`](PROJECT-FOUNDATION.md) — the shared incident flow, scenario drafts, healthy-state checks, and action-risk levels.
3. [`week1-sample-app/README.md`](week1-sample-app/README.md) — how to run the local stack.
4. [`week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md`](week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md) — Week 1 deliverables and concepts.
5. [`week1-sample-app/docs/model-baseline.md`](week1-sample-app/docs/model-baseline.md) — the logistic-regression baseline and what data it needs.
6. [`week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md) — Prometheus, Grafana, fault injection, and the Week 2 walkthrough.
7. [`week1-sample-app/docs/WEEK-3-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-3-LEARNING-GUIDE.md) — Loki logs, Gemini AI evidence-grounded diagnosis, feature extraction, Brier calibration, regret math, and small-sample statistics.
8. [`week1-sample-app/docs/WEEK-4-AND-5-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-4-AND-5-LEARNING-GUIDE.md) — Autonomous remediation tools, R0–R3 safety gate, 20-probe recovery verification, class-imbalance handling, and Week 5 `scikit-learn` Outcome Prediction Engine.
9. [`week1-sample-app/docs/WEEK-6-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-6-LEARNING-GUIDE.md) — Experience retrieval, UCB1, safe exploration, and estimated decision regret.
10. [`week1-sample-app/docs/WEEK-7-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-7-LEARNING-GUIDE.md) — Balanced policy comparisons, uncertainty, and held-out scenario reporting.

## Start the local project

Copy `week1-sample-app/.env.example` to `week1-sample-app/.env` and set `GEMINI_API_KEY` from Google AI Studio for live diagnosis and the Week 7 Gemini action-selection baseline. `.env` is ignored by Git; never commit or share the key. With no key, diagnosis uses its built-in deterministic analyzer, while the Gemini-only selector is unavailable.

In PowerShell:

```powershell
cd "week1-sample-app"
docker compose up --build -d
docker compose ps
```

Open the SRE Agent Console at `http://localhost:8080`, Prometheus at `http://localhost:9090`, Loki at `http://localhost:3100/ready`, and Grafana at `http://localhost:3000` (`admin` / `local_grafana_only`).

## Deploy to Render

The repository includes a Render Blueprint in [`render.yaml`](render.yaml). Push the repository to GitHub, then create a **Blueprint** in Render from that repository and apply it. It provisions the web app, PostgreSQL, and Redis-compatible cache. Deployment notes and demo limitations are in [`week1-sample-app/README.md`](week1-sample-app/README.md#deploy-to-render).

## Week 2–7 verification checklist

- [x] `docker compose config` completes without errors with valid Prometheus (`v3.1.0`), Loki (`3.0.0`), and Grafana (`11.4.0`) images.
- [x] Injecting a fault automatically logs an `open` incident with a `run_id` in PostgreSQL (`incidents`) and emits structured logs (`application_logs` + Loki).
- [x] Clearing a fault resolves the incident and computes recovery duration.
- [x] Clicking **Run AI Diagnosis** (`POST /api/diagnose`) produces a schema-validated root cause, confidence score, and verified `evidence_refs` without ground-truth leakage.
- [x] Feature vectors are automatically extracted and saved to `experience_records`.
- [x] Clicking **Simulate 8-Incident Evaluation Batch** populates Brier calibration scores, 5-bin reliability metrics, 95% Wilson confidence intervals, and cumulative regret ($R_T$).
- [x] Week 6 proposals retrieve prior completed action outcomes by diagnosed component and use UCB1 only among safety-gate-approved candidates.
- [x] Week 7 suite compares rule-based, ML, UCB, and Gemini action selection on balanced local scenario runs, reporting sample counts and Wilson intervals.
- [x] Strict leave-one-scenario-out evaluation is surfaced; a new fifth failure mechanism is still needed before claiming unseen-variant generalization.
