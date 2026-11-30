# Repository audit

Audit date: 2026-11-30. Base branch: `main` at `a16e5cc4b97af9fbcf302b8555e7bf7cabb3b77e` (`origin/main`, clean working tree). Work branch: `feature/testing-aligned-build`, created from that commit before this file. No pre-existing feature branch used that name.

This audit was written before testing-aligned feature code. Raw baseline command output is in `docs/testing/reports/2026-11-30/` and is not edited later.

## (a) Commit timeline and inferred intent

| Commit | Author | Date | Message | Intent inferred from the diff and later comments |
|---|---|---|---|---|
| `9b24677` | TheegalaYeseswini | 2026-10-24 | Add Week 1 SRE sample app | Local Docker Compose sample: FastAPI, Postgres, Redis, nginx console, diagnosis JSON schema, experience-record schema, prompt draft. |
| `987ee11` | TheegalaYeseswini | 2026-11-15 | Add project docs and Week 2 implementation | Shared foundation doc, 8-week plan, Prometheus/Grafana, fault switches, incident CRUD, experience writes. |
| `64fcd4f` | Aryankumar005 | 2026-11-17 | Complete Week 2 fixes, Week 3 diagnosis + Loki, Week 4 remediation MVP + safety gate, and Week 5 ML outcome predictor | Loki, Gemini-or-rule diagnosis, R0–R3 safety gate, scikit-learn outcome model, audit log. |
| `0f574aa` | Aryankumar005 | 2026-11-17 | Add review fixes and latest updates | `REVIEW-FIXES.md`: real HTTP probes, atomic execute claim, approval default off, out-of-fold metrics, first pytest suite. |
| `a16e5cc` | TheegalaYeseswini | 2026-11-26 | Add Week 6 learning and Week 7 evaluation | UCB1 among approved actions, Wilson intervals, policy comparison. |

`git shortlog -sn --all`: TheegalaYeseswini 3, Aryankumar005 2. `git log` bodies are empty. No commit notes (`git notes`) were present. Inline comments in `week4_5.py` and `REVIEW-FIXES.md` are the design record: do not leak ground truth into features, do not invent probe results, do not execute R3, do not double-execute.

Commit-message convention observed on `main`: one imperative sentence, title case on the verb, no trailer, no requirement IDs, no scope prefix. This branch keeps that sentence shape and adds requirement, test, or anomaly IDs because the testing specification requires them. See section (f).

## (b) Tracked file inventory

38 tracked paths (`git ls-files`). No Git LFS pointers and no binary blobs. Grafana dashboard JSON files are text. Lockfiles: none.

| Group | Paths | Role |
|---|---|---|
| M1 infrastructure | `week1-sample-app/docker-compose.yml`, `api/Dockerfile`, `prometheus/prometheus.yml`, `grafana/**` | One API, Postgres 16, Redis 7, Prometheus, Loki, Grafana, nginx frontend. No cAdvisor, no separate checkout service, no Docker socket mount. |
| M2 LLM / diagnosis | `api/week3.py`, `prompts/diagnosis.prompt.md`, `schemas/diagnosis.schema.json`, `examples/` | Gemini (`google-genai`) with a deterministic evidence analyzer when `GEMINI_API_KEY` is empty. |
| M3 analytics / learning | `api/week4_5.py` (logistic regression, Brier-related week-5 metrics), `api/week6_7.py` (UCB1, Wilson), `schemas/experience-record.schema.json`, `docs/model-baseline.md` | Outcome model and experience rows. Learning is UCB plus logistic regression, not a Beta-prior calibrator. |
| M4 backend / API / DB | `api/app.py`, `api/week2.py`, `api/week4_5.py` | FastAPI, psycopg, Redis ping, incidents, audit_logs, safety gate, remediation execution against in-process fault flags. |
| M5 frontend | `frontend/index.html`, `frontend/week2.js` | Static nginx console. It calls the API. It is not React, TypeScript, Tailwind, or Recharts. |
| Contracts | `week1-sample-app/schemas/*.json` | Diagnosis and experience-record schemas only. Not under `/contracts`. |
| Tests | `tests/conftest.py`, `tests/test_api.py`, `tests/test_week6_7.py`, `requirements-dev.txt` | Eight API integration tests (skip without Postgres) and three UCB/Wilson unit tests. |
| Docs | `README.md`, `PROJECT-FOUNDATION.md`, `REVIEW-FIXES.md`, `SRE-Agent-Plan-With-Learning.md`, `week1-sample-app/docs/WEEK-*.md` | Week plan and review notes. No SRS IDs, no UML models, no testing lecture pack. |
| Infra / CI | `.gitignore`, `.env.example` | Secret ignore rules exist. No GitHub Actions workflow. |

## (c) As-built versus the target system and the testing lecture

The as-built system is a week-stacked sample inside `week1-sample-app`. It already monitors one API, injects four scripted faults, diagnoses with Gemini or a rule analyzer, proposes remediations, requires a human flag before execution, verifies with HTTP probes, and stores outcomes for a logistic model and UCB selection.

Gaps against the target pipeline and the Software Testing lecture:

- Catalogue faults are `api_latency`, `database_unavailable`, `cache_unavailable`, and `api_error_spike`. The target catalogue is `cpu_spike`, `memory_leak_oom`, `db_pool_exhaustion`, `service_crash`.
- Allow-list is an R0–R3 tool registry (clear fault, restart local dependency, block R3). The target allow-list is `restart_service`, `scale_to_n`, `set_config_and_recreate`, enforced by a Docker executor with the socket mounted only on that container.
- Detection is Prometheus queries plus a 60-second in-process window (`compute_local_rolling_telemetry`). It does not implement rolling-baseline z-score, EWMA, cold-start static thresholds, `k=3` consecutive breaches, or a standard-deviation floor.
- There is no enforced state table `Idle → Investigating → Diagnosed → Executing → Resolved|Failed → Learning` with `Rejected`, `Closed`, and `Expired`.
- Diagnosis calls Gemini, not a local Ollama model. Invalid model output is sanitized. A rule analyzer exists and is the right modular-redundancy idea, but it is not specified as one retry then fallback with catalogue rejection.
- Prediction is logistic regression plus UCB1. Week 3 records Brier-style calibration on diagnosis confidence. There is no per-`(root_cause, action)` Beta prior that recalibrates predicted versus actual outcomes.
- API shape is `/api/incidents` and `/api/diagnose`, not the target `/incidents/{id}/approve|reject|diagnosis` contract set. `/health` exists.
- No `pgvector` similar-incident retrieval, no Celery/RQ worker, no cAdvisor, no React dashboard, no OpenAPI contracts under `/contracts`, no Mermaid models, no lecture test pack, no CI gate that runs static analysis before tests.

`REVIEW-FIXES.md` already states that Docker, Prometheus, Grafana, and live Gemini were not executed in the review environment. That limitation is still true on this machine (section e).

## (d) Classification

| Item | Class | Why |
|---|---|---|
| `app.py` lifespan, `/health`, `/metrics`, demo auth, fault effects on `/api/summary` | Reusable as-is | Matches the local sample and the review fixes. New pipeline code will not rewrite it. |
| `week2.py` incident tables, fault injection, telemetry fallback | Reusable with extension | Keep the four original scenarios. Add the closed catalogue beside them. |
| `week3.py` evidence grounding, schema validation, Loki push, rule analyzer | Reusable with extension | Grounding and “no key → deterministic analyzer” stay. Ollama belongs in the new diagnosis path. |
| `week4_5.py` `evaluate_safety_gate`, audit insert, atomic executing claim, real probes | Reusable with extension | Same safety intent as the target gate. The target allow-list and intent-before-Docker-call are new code, not a silent rewrite of the R0–R3 registry. |
| `week4_5.py` logistic model and `week6_7.py` UCB | Reusable as-is for the legacy loop | The target learning loop is outcome-calibrated Beta/Brier prediction. UCB remains the Week 6 policy and is not renamed to reinforcement learning. |
| `frontend/index.html` + `week2.js` | Reusable as-is | Legacy console. A React dashboard is added separately and only talks to HTTP. |
| `tests/test_api.py`, `tests/test_week6_7.py` | Reusable as-is | They encode review fixes. They are not weakened. |
| Compose stack | Reusable with extension | Missing executor socket isolation, cAdvisor, checkout service, and the other demo services. |
| Target detector, state machine, Docker executor, contracts, lecture tests, CI, models | Missing | Not in `git ls-files`. |
| Duplicated schemas | Duplicated concern | `schemas/diagnosis.schema.json` overlaps the target diagnosis contract. Both stay; `/contracts` becomes the authoritative set for the new API. |
| Broken on this machine | Environment, not a logic edit yet | Import of `psycopg` fails, so the existing suite cannot collect. See ANOM-001. |

## (e) Baseline test, linter, and coverage results

Recorded from the system interpreter before a project virtualenv existed:

- `python -m pytest week1-sample-app/tests --tb=short` → **2 errors, 0 passed, 0 failed, 0 skipped**. Collection stopped on `ModuleNotFoundError: No module named 'psycopg'` in `test_api.py` and `week6_7.py`. Log: `docs/testing/reports/2026-11-30/baseline-pytest.txt`.
- `ruff` and `mypy`: not installed. No lint counts.
- Coverage: no number. The suite did not collect.
- Docker CLI: not on `PATH`. Postgres and Redis services are not installed, so the existing tests’ documented skip path (`PostgreSQL not reachable`) was never reached.
- Node.js 24.21.0 is installed. No frontend toolchain files exist to lint.

ANOM-001 (environment): legacy tests cannot be imported without `psycopg` and the rest of `week1-sample-app/api/requirements.txt`. ANOM-002 (environment): Docker is absent, so Compose installation and end-to-end scrape tests cannot be executed here.

## (f) Code style, naming, and commit conventions

- Python modules are named by course week (`week2.py`, `week3.py`, `week4_5.py`, `week6_7.py`), not by pipeline stage.
- Functions and variables are `snake_case`. Pydantic models are `PascalCase`. FastAPI routes prefer `/api/...` plus hidden `/_test/faults/...`.
- SQL is inline psycopg with `%s` placeholders. JSON columns use `JSONB`.
- Comments cite the week and member (M1–M5) and explain why a field is excluded (ground truth, in-sample score).
- Formatting is not enforced by Ruff in-repo. Indentation is 4 spaces. Line length is often past 100 characters in `week3.py` and `week4_5.py`.
- Tests use plain `test_*` functions, `httpx`, and a session-scoped uvicorn thread. No pytest markers.
- Commit convention on `main`: imperative sentence, no issue id. This branch’s convention: the same sentence, plus a body that states why and cites `FR-x`, `NFR-x`, `ANOM-x`, or a test id.

## (g) Technical, hardware, and testing risks

- Docker, Prometheus, Loki, Grafana, and a browser demo cannot be executed until Docker is installed. Any NFR that needs a live scrape or a rendered dashboard stays unmeasured.
- Python 3.14 is the only interpreter on `PATH`. Wheels for FastAPI and Pydantic installed into `.venv` after this audit. `scikit-learn` and `google-genai` were not part of that install; the legacy app still imports them when the API module loads.
- Gemini is a hosted API. The target stack asks for a local Ollama model. Keeping both is an explicit decision (`docs/decisions/ADR-001.md` onward), not a silent swap that deletes Week 3.
- The legacy faults are scripted log lines (`REVIEW-FIXES.md`). A high diagnosis score on those strings does not transfer to arbitrary production incidents. Reports must keep saying “injected”.
- There is no CI, so static analysis has never gated dynamic tests.
- Approval and execution logic is spread across `week4_5.py` (about 1,500 lines). New safety code is a separate module so the legacy tests remain the regression net for the old gate.
- OneDrive hosts the working copy (`C:\Users\HP\OneDrive\Documents\GitHub\SRE-AGENT`). Sync clients can lock files during installs and test runs.

## Decisions already fixed by this audit

Feature work extends `week1-sample-app` and adds a stage-oriented package plus `/contracts`, tests, and lecture documents. It does not delete week modules or rewrite their tests to make the baseline pass.
