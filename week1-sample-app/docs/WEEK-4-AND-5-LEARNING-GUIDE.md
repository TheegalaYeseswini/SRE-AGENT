# Week 4 & Week 5 — Autonomous Remediation MVP, R0–R3 Safety Gate & ML Outcome Prediction Engine (Zero to Advanced Guide)

## 1. Big Picture: What Do Week 4 and Week 5 Do?

- **Week 4 ("Agent + Tools — First Complete MVP"):** Connects the AI's **Diagnosis** to real **Remediation Tools** (`disable_api_latency_switch`, `clear_api_error_switch`, `restore_database_connection`, `restore_cache_connection`, `query_health_and_logs`, and `drop_and_recreate_public_schema`). It enforces an **R0–R3 Safety Gate**, executes the approved fix inside an isolated sandbox (`staging-local-sandbox`), fires **20 synthetic requests** to verify the app actually recovered, measures **MTTR (Mean Time To Recovery)** in seconds, and records the **Week 4 "Before" Baseline** (naive action selection).
- **Week 5 ("Outcome Prediction Engine"):** Trains two supervised **Machine Learning models** (`scikit-learn` `LogisticRegression` for success probability and `Ridge` regression for expected MTTR) on the completed runs in `experience_records`. Now, **before** executing any fix, the agent asks the ML model to score all 4 candidate tools and picks the safe candidate with the highest predicted recovery probability and lowest predicted MTTR.

---

## 2. Role-by-Role Breakdown (Zero to Advanced)

### M1: Safe Sandbox Namespace (Week 4) & Repeatable Failure Re-Runs (Week 5)
- **Why Sandbox Isolation Matters:** An autonomous agent must never have permission to wipe production databases. Every tool in `REMEDIATION_TOOLS` (`api/week4_5.py`) declares a `namespace` (`staging-local-sandbox`) and `target_component` (`api`, `database`, `cache`). Any tool targeting `production-cluster` (such as `drop_and_recreate_public_schema`) is immediately rejected by `evaluate_safety_gate()`.
- **Idempotent Scenario Re-Runs (`inject_scenario_with_telemetry`):** To train an ML model in Week 5, we need dozens of clean, reproducible incident runs. Our helper resets `active_faults`, clears stale telemetry buffers, injects a fault, records synthetic traffic + Loki logs, runs remediation + verification, and cleans up automatically.

### M2: Candidate Generation (Week 4) & Injecting ML Predictions into Decisions (Week 5)
- For every incident, `build_ranked_candidates()` generates **4 candidate remediation actions**.
- In **Week 4 Naive Mode (`policy_mode="week4_naive"`)**, the agent does not have a trained ML model yet—it relies on static heuristic ordering (and during exploration runs, tests suboptimal candidates too).
- In **Week 5 ML Mode (`policy_mode="week5_ml"`)**, the agent passes the 18-dimensional pre-action feature vector for each candidate to `predict_candidate_outcomes()`, receives `predicted_success_probability` ($\hat{p} \in [0, 1]$) and `predicted_mttr_seconds`, and ranks safe (`R0`–`R2`) candidates by highest $\hat{p}$.

### M3: Class-Imbalance Handling (Week 4) & Logistic Regression + Calibration Curve (Week 5)
- **What is Class Imbalance?** If an agent only ever executes the right fix, 100% of rows in `experience_records` have `outcome.status = "success"` ($y = 1$). A supervised classifier (`LogisticRegression`) cannot learn what causes a fix to *fail* if it never sees $y = 0$ examples!
- **How We Solve It:**
  1. During the Week 4 baseline phase, our suite tests both matching and mismatched candidate actions (plus an `R3` blocked attempt), producing both `success` ($y=1$) and `failure` ($y=0$) records.
  2. We train `LogisticRegression(class_weight="balanced", C=1.5)`, which weights each class inversely proportional to its frequency:
     $$w_{\text{class } c} = \frac{N_{\text{total}}}{2 \cdot N_c}$$
- **How the 18 Features Work (`FEATURE_NAMES` in `api/week4_5.py`):**
  - 5 Telemetry features (`p95_latency`, `p95_ratio_to_baseline`, `5xx_rate`, `request_rate`, `diagnosis_confidence`)
  - 4 Log indicator features (`log_db_error_present`, `log_cache_error_present`, `log_api_500_present`, `log_slow_route_present`)
  - 3 Diagnosed component one-hot features (`diag_is_api`, `diag_is_database`, `diag_is_cache`)
  - 5 Candidate action one-hot features (`act_is_disable_latency`, `act_is_clear_error`, `act_is_restore_db`, `act_is_restore_cache`, `act_is_query_only`)
  - 1 Domain alignment interaction feature (`action_fault_signature_alignment`)

### M4: R0–R3 Risk Gate, Audit Trail (Week 4) & Model Serving + `prediction_logs` (Week 5)
- **Risk Levels (`PROJECT-FOUNDATION.md`):**
  - **`R0` (Read-Only):** `query_health_and_logs` — runs automatically (`approval_status = "not_required"`).
  - **`R1` (Low Risk):** `disable_api_latency_switch`, `clear_api_error_switch` — reversible local switches; requires operator approval (`approval_status = "approved"`).
  - **`R2` (Moderate Risk):** `restore_database_connection`, `restore_cache_connection` — shared dependency recovery; requires operator approval.
  - **`R3` (High Risk):** `drop_and_recreate_public_schema` — destructive operation; **permanently blocked** (`execution_status = "blocked_by_safety_gate"`).
- **Predicted-vs-Chosen Pair Logging (`prediction_logs` table):** Every time a remediation executes, all 4 candidate actions and their predicted probabilities (`was_chosen: true/false`, `predicted_success_prob`, `actual_outcome_status`) are stored in PostgreSQL for post-hoc audit and Week 6 bandit learning.

### M5: End-to-End 4-Stage Pipeline Dashboard & Calibration Evaluation
- Open `http://localhost:8080`:
  1. Click the purple **"Run Complete Week 4+5 Training & Baseline Suite (25 Runs)"** button in the top-right header to run the Week 4 "Before" Baseline, train the Week 5 `scikit-learn` predictor, and run the Week 5 "After" ML-Guided policy.
  2. Inject any fault (e.g., **Database unavailable (503)**) and click the orange **"3. Propose Fixes + ML Predictions (Wk 4–5)"** button to see the 4 candidate actions, their `R0`–`R3` risk badges, and their live ML predicted success probabilities.
  3. Click **"★ Approve & Execute (Recommended)"** on the top candidate row (or click **"Test R3 Gate Block"** on the `R3` row to watch the Safety Gate block a destructive command in real time!).
