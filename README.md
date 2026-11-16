# Outcome-Calibrated Autonomous AI SRE Agent

This repository is being built week by week as both a project and a learning exercise. The current implementation covers the **Week 1 sample service**, **Week 2 observability & auditable incident logging**, and **Week 3 Loki log aggregation, Gemini AI grounded diagnosis, feature extraction, calibration (Brier score), and cumulative regret tracking**.

## Read these first

1. [`SRE-Agent-Plan-With-Learning.md`](SRE-Agent-Plan-With-Learning.md) — the eight-week project and learning plan.
2. [`PROJECT-FOUNDATION.md`](PROJECT-FOUNDATION.md) — the shared incident flow, scenario drafts, healthy-state checks, and action-risk levels.
3. [`week1-sample-app/README.md`](week1-sample-app/README.md) — how to run the local stack.
4. [`week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md`](week1-sample-app/docs/WEEK-1-LEARNING-REPORT.md) — Week 1 deliverables and concepts.
5. [`week1-sample-app/docs/model-baseline.md`](week1-sample-app/docs/model-baseline.md) — the logistic-regression baseline and what data it needs.
6. [`week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-2-LEARNING-GUIDE.md) — Prometheus, Grafana, fault injection, and the Week 2 walkthrough.
7. [`week1-sample-app/docs/WEEK-3-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-3-LEARNING-GUIDE.md) — Loki logs, Gemini AI evidence-grounded diagnosis, feature extraction, Brier calibration, regret math, and small-sample statistics.
8. [`week1-sample-app/docs/WEEK-4-AND-5-LEARNING-GUIDE.md`](week1-sample-app/docs/WEEK-4-AND-5-LEARNING-GUIDE.md) — Autonomous remediation tools, R0–R3 safety gate, 20-probe recovery verification, class-imbalance handling, and Week 5 `scikit-learn` Outcome Prediction Engine.

## Start the local project

Optional: Copy `week1-sample-app/.env.example` to `week1-sample-app/.env` and set `GEMINI_API_KEY` from Google AI Studio (if omitted, the API uses its built-in deterministic evidence-grounded analyzer).

In PowerShell:

```powershell
cd "week1-sample-app"
docker compose up --build -d
docker compose ps
```

Open the SRE Agent Console at `http://localhost:8080`, Prometheus at `http://localhost:9090`, Loki at `http://localhost:3100/ready`, and Grafana at `http://localhost:3000` (`admin` / `local_grafana_only`).

## Week 2 & Week 3 verification checklist

- [x] `docker compose config` completes without errors with valid Prometheus (`v3.1.0`), Loki (`3.0.0`), and Grafana (`11.4.0`) images.
- [x] Injecting a fault automatically logs an `open` incident with a `run_id` in PostgreSQL (`incidents`) and emits structured logs (`application_logs` + Loki).
- [x] Clearing a fault resolves the incident and computes recovery duration.
- [x] Clicking **Run AI Diagnosis** (`POST /api/diagnose`) produces a schema-validated root cause, confidence score, and verified `evidence_refs` without ground-truth leakage.
- [x] Feature vectors are automatically extracted and saved to `experience_records`.
- [x] Clicking **Simulate 8-Incident Evaluation Batch** populates Brier calibration scores, 5-bin reliability metrics, 95% Wilson confidence intervals, and cumulative regret ($R_T$).
