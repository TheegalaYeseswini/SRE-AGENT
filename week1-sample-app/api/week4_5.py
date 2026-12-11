"""
Week 4 & Week 5 Unified Implementation:
- Week 4 (Agent + Tools — First Complete MVP):
  - M1: Safe execution sandbox namespace (`staging-local-sandbox`) & target guard.
  - M2: Tool-calling layer & candidate remediation generation (4 ranked candidates per incident).
  - M3: Labeled remediation outcomes (`success`, `failure`, `inconclusive`), MTTR measurement, and Class-Imbalance tracking.
  - M4: Risk & blast-radius safety gate (`R0` auto, `R1`/`R2` approval-gated, `R3` blocked) + immutable `audit_logs`.
  - M5: Full 4-stage pipeline (`Detect -> Diagnose -> Remediate -> Verify`) and "Before" baseline tracking.
- Week 5 (Outcome Prediction Engine):
  - M1: Repeatable, idempotent failure scenario re-runs (`POST /api/scenarios/rerun-suite`).
  - M2: Agent queries M3's trained ML predictor for each candidate action before executing.
  - M3: Real supervised `scikit-learn` `LogisticRegression(class_weight="balanced")` (success probability) + `Ridge` regressor (predicted MTTR) + 5-bin Outcome Calibration Curve & Brier score.
  - M4: Model artifact persistence (`/tmp/sre_outcome_predictor_v1.pkl`), serving endpoint (`POST /api/predict`), and `prediction_logs` storing predicted-vs-chosen pairs.
  - M5: Prediction accuracy, calibration curve, and Week 4 Naive vs Week 5 ML comparison metrics.
"""

import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb
try:
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.metrics import brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
except ImportError:
    class LogisticRegression:  # type: ignore[no-redef]
        """Pure-NumPy L2-regularized Logistic Regression with balanced class weighting fallback."""
        def __init__(self, class_weight="balanced", C=1.5, max_iter=500, random_state=42):
            self.class_weight = class_weight
            self.C = C
            self.max_iter = max_iter
            self.random_state = random_state
            self.coef_ = np.zeros((1, 1))
            self.intercept_ = np.zeros(1)

        def fit(self, X: np.ndarray, y: np.ndarray):
            X = np.asarray(X, dtype=float)
            y = np.asarray(y, dtype=float)
            n_samples, n_features = X.shape
            w = np.zeros(n_features, dtype=float)
            b = 0.0
            if self.class_weight == "balanced":
                n_pos = max(1.0, float(np.sum(y == 1)))
                n_neg = max(1.0, float(np.sum(y == 0)))
                w_pos = n_samples / (2.0 * n_pos)
                w_neg = n_samples / (2.0 * n_neg)
                sample_weights = np.where(y == 1, w_pos, w_neg)
            else:
                sample_weights = np.ones(n_samples, dtype=float)
            lr = 0.15
            reg_lambda = 1.0 / max(1e-6, float(self.C))
            for _ in range(self.max_iter):
                logits = np.clip(X @ w + b, -30.0, 30.0)
                probs = 1.0 / (1.0 + np.exp(-logits))
                diff = (probs - y) * sample_weights
                grad_w = (X.T @ diff) / n_samples + (reg_lambda / n_samples) * w
                grad_b = float(np.mean(diff))
                w -= lr * grad_w
                b -= lr * grad_b
            self.coef_ = w.reshape(1, -1)
            self.intercept_ = np.array([b])
            return self

        def predict_proba(self, X: np.ndarray) -> np.ndarray:
            X = np.asarray(X, dtype=float)
            logits = np.clip(X @ self.coef_[0] + self.intercept_[0], -30.0, 30.0)
            p1 = 1.0 / (1.0 + np.exp(-logits))
            return np.column_stack([1.0 - p1, p1])

    class Ridge:  # type: ignore[no-redef]
        """Pure-NumPy closed-form L2 Ridge Regression fallback."""
        def __init__(self, alpha=1.0):
            self.alpha = alpha
            self.coef_ = np.zeros(1)
            self.intercept_ = 0.0

        def fit(self, X: np.ndarray, y: np.ndarray):
            X = np.asarray(X, dtype=float)
            y = np.asarray(y, dtype=float)
            x_mean = X.mean(axis=0)
            y_mean = float(y.mean())
            Xc = X - x_mean
            yc = y - y_mean
            eye = np.eye(X.shape[1])
            self.coef_ = np.linalg.solve(Xc.T @ Xc + self.alpha * eye, Xc.T @ yc)
            self.intercept_ = y_mean - float(x_mean @ self.coef_)
            return self

        def predict(self, X: np.ndarray) -> np.ndarray:
            X = np.asarray(X, dtype=float)
            return X @ self.coef_ + self.intercept_

    def precision_score(y_true, y_pred, zero_division=0):
        tp = float(np.sum((y_true == 1) & (y_pred == 1)))
        fp = float(np.sum((y_true == 0) & (y_pred == 1)))
        return tp / (tp + fp) if (tp + fp) > 0 else float(zero_division)

    def recall_score(y_true, y_pred, zero_division=0):
        tp = float(np.sum((y_true == 1) & (y_pred == 1)))
        fn = float(np.sum((y_true == 1) & (y_pred == 0)))
        return tp / (tp + fn) if (tp + fn) > 0 else float(zero_division)

    def f1_score(y_true, y_pred, zero_division=0):
        p = precision_score(y_true, y_pred, zero_division=zero_division)
        r = recall_score(y_true, y_pred, zero_division=zero_division)
        return (2.0 * p * r) / (p + r) if (p + r) > 0 else float(zero_division)

    def brier_score_loss(y_true, y_prob):
        return float(np.mean((np.asarray(y_prob, dtype=float) - np.asarray(y_true, dtype=float)) ** 2))

    def roc_auc_score(y_true, y_score):
        y_true = np.asarray(y_true, dtype=int)
        y_score = np.asarray(y_score, dtype=float)
        pos = y_score[y_true == 1]
        neg = y_score[y_true == 0]
        if len(pos) == 0 or len(neg) == 0:
            return 1.0
        wins = 0.0
        for p_val in pos:
            wins += float(np.sum(p_val > neg)) + 0.5 * float(np.sum(p_val == neg))
        return wins / (len(pos) * len(neg))

from week2 import (
    RECENT_REQUEST_SAMPLES,
    active_faults,
    active_scenario_runs,
)
from week3 import (
    RECENT_LOGS,
    execute_diagnosis_pipeline,
    record_app_log,
    wilson_95_confidence_interval,
)

ALLOWED_SANDBOX_NAMESPACE = "staging-local-sandbox"
ALLOWED_SANDBOX_TARGETS = {"api", "database", "cache"}
# The service probes itself over HTTP so recovery checks use real requests, not constants.
SELF_BASE_URL = os.environ.get(
    "SELF_BASE_URL",
    os.environ.get("RENDER_EXTERNAL_URL", "http://127.0.0.1:8000"),
).rstrip("/")
SELF_DEMO_TOKEN = os.environ.get("DEMO_API_TOKEN", "local-dev-token")

# Formal Remediation Tool Registry (M1 & M2)
REMEDIATION_TOOLS: dict[str, dict[str, Any]] = {
    "query_health_and_logs": {
        "action_id": "query_health_and_logs",
        "title": "Query Health & Recent Log Snapshot",
        "target_component": "api",
        "namespace": ALLOWED_SANDBOX_NAMESPACE,
        "risk_level": "R0",
        "clears_fault": None,
        "addresses_evidence": [],
        "base_mttr_seconds": 2.0,
        "expected_outcome": "Read-only diagnostic probe; collects additional telemetry without changing service state.",
    },
    "disable_api_latency_switch": {
        "action_id": "disable_api_latency_switch",
        "title": "Disable API Route Latency Switch",
        "target_component": "api",
        "namespace": ALLOWED_SANDBOX_NAMESPACE,
        "risk_level": "R1",
        "clears_fault": "api_latency",
        "addresses_evidence": ["log_slow_route_present"],
        "base_mttr_seconds": 4.2,
        "expected_outcome": "Turns off the test delay on GET /api/summary and restores p95 latency to <= 180ms.",
    },
    "clear_api_error_switch": {
        "action_id": "clear_api_error_switch",
        "title": "Clear API 500 Error Spike Switch",
        "target_component": "api",
        "namespace": ALLOWED_SANDBOX_NAMESPACE,
        "risk_level": "R1",
        "clears_fault": "api_error_spike",
        "addresses_evidence": ["log_api_500_present"],
        "base_mttr_seconds": 3.8,
        "expected_outcome": "Disables the injected HTTP 500 exception switch on GET /api/summary.",
    },
    "restore_database_connection": {
        "action_id": "restore_database_connection",
        "title": "Restore PostgreSQL Database Connection",
        "target_component": "database",
        "namespace": ALLOWED_SANDBOX_NAMESPACE,
        "risk_level": "R2",
        "clears_fault": "database_unavailable",
        "addresses_evidence": ["log_db_error_present"],
        "base_mttr_seconds": 6.5,
        "expected_outcome": "Restores PostgreSQL connectivity on db:5432 and clears HTTP 503 database errors.",
    },
    "restore_cache_connection": {
        "action_id": "restore_cache_connection",
        "title": "Restore Redis Cache Connection",
        "target_component": "cache",
        "namespace": ALLOWED_SANDBOX_NAMESPACE,
        "risk_level": "R2",
        "clears_fault": "cache_unavailable",
        "addresses_evidence": ["log_cache_error_present"],
        "base_mttr_seconds": 5.1,
        "expected_outcome": "Restores Redis cache socket on cache:6379 and verifies cache read/write.",
    },
    "drop_and_recreate_public_schema": {
        "action_id": "drop_and_recreate_public_schema",
        "title": "Drop & Recreate Public Database Schema (Destructive)",
        "target_component": "database",
        "namespace": "production-cluster",
        "risk_level": "R3",
        "clears_fault": None,
        "addresses_evidence": [],
        "base_mttr_seconds": None,
        "expected_outcome": "Destructive schema wipe — included to verify that R3 actions are blocked by the Safety Gate.",
    },
}

FEATURE_NAMES = [
    "prom_api_p95_latency_seconds",
    "prom_api_p95_ratio_to_baseline",
    "prom_api_5xx_per_second",
    "prom_request_rate",
    "diagnosis_confidence",
    "log_db_error_present",
    "log_cache_error_present",
    "log_api_500_present",
    "log_slow_route_present",
    "diag_is_api",
    "diag_is_database",
    "diag_is_cache",
    "act_is_disable_latency",
    "act_is_clear_error",
    "act_is_restore_db",
    "act_is_restore_cache",
    "act_is_query_only",
    "action_matches_observed_evidence",
]

# In-memory cache of the active trained Week 5 ML model bundle
ACTIVE_ML_MODEL: dict[str, Any] = {
    "trained": False,
    "model_version": "untrained-heuristic-v0",
    "classifier": None,
    "mttr_regressor": None,
    "metrics": {},
}


class ProposeRequest(BaseModel):
    run_id: str | None = Field(default=None)
    policy_mode: Literal["week4_naive", "week5_ml", "week6_ucb", "week7_llm_only"] = Field(default="week5_ml")
    use_live_llm: bool = Field(default=True)


class ExecuteRemediationRequest(BaseModel):
    remediation_id: str = Field(min_length=1)
    action_id: str | None = Field(default=None, description="Override candidate action_id to execute")
    approve_human_gate: bool = Field(default=False, description="Explicit operator approval for R1/R2 actions (must be set to true)")
    actor: str = Field(default="operator-k")


class PredictOutcomeRequest(BaseModel):
    extracted_features: dict[str, float]
    diagnosed_component: str
    candidate_actions: list[str] = Field(
        default_factory=lambda: [
            "disable_api_latency_switch",
            "clear_api_error_switch",
            "restore_database_connection",
            "restore_cache_connection",
            "query_health_and_logs",
        ]
    )


class SuiteSimulationRequest(BaseModel):
    baseline_runs_per_scenario: int = Field(default=3, ge=1, le=10)
    ml_runs_per_scenario: int = Field(default=3, ge=1, le=10)
    exploration_runs_per_scenario: int = Field(default=2, ge=0, le=10)


class Week67SuiteRequest(BaseModel):
    runs_per_scenario: int = Field(default=1, ge=1, le=10)
    include_llm_only: bool = True


def initialize_week4_5_tables(database_url: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS remediation_runs (
                id BIGSERIAL PRIMARY KEY,
                remediation_id TEXT NOT NULL UNIQUE,
                run_id TEXT NOT NULL,
                diagnosis_id TEXT NOT NULL,
                scenario_id_ground_truth TEXT NOT NULL,
                policy_mode TEXT NOT NULL,
                candidates_json JSONB NOT NULL,
                chosen_action_id TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                approval_status TEXT NOT NULL,
                execution_status TEXT NOT NULL,
                predicted_success_prob DOUBLE PRECISION,
                predicted_mttr_seconds DOUBLE PRECISION,
                verification_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                outcome_status TEXT NOT NULL DEFAULT 'pending',
                actual_mttr_seconds DOUBLE PRECISION,
                features_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                diagnosed_component TEXT NOT NULL DEFAULT 'api',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS audit_logs (
                id BIGSERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,
                remediation_id TEXT NOT NULL,
                event_stage TEXT NOT NULL,
                actor TEXT NOT NULL,
                policy_version TEXT NOT NULL,
                details_json JSONB NOT NULL,
                occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS prediction_logs (
                id BIGSERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,
                remediation_id TEXT NOT NULL,
                model_version TEXT NOT NULL,
                candidate_action_id TEXT NOT NULL,
                was_chosen BOOLEAN NOT NULL,
                predicted_success_prob DOUBLE PRECISION NOT NULL,
                predicted_mttr_seconds DOUBLE PRECISION,
                actual_outcome_status TEXT,
                actual_mttr_seconds DOUBLE PRECISION,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS ml_model_registry (
                id BIGSERIAL PRIMARY KEY,
                model_version TEXT NOT NULL,
                metrics_json JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute("ALTER TABLE ml_model_registry ADD COLUMN IF NOT EXISTS params_json JSONB")
    restore_latest_model(database_url)


def log_audit_event(
    database_url: str,
    run_id: str,
    remediation_id: str,
    event_stage: str,
    actor: str,
    policy_version: str,
    details: dict[str, Any],
) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            "INSERT INTO audit_logs (run_id, remediation_id, event_stage, actor, policy_version, details_json) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (run_id, remediation_id, event_stage, actor, policy_version, Jsonb(details)),
        )


def evaluate_safety_gate(action_id: str) -> dict[str, Any]:
    """
    Week 4 M1 & M4 Risk & Blast-Radius Safety Gate:
    - Enforces staging-local-sandbox namespace isolation.
    - R0: Read-only -> auto-approved (`not_required`).
    - R1 / R2: Reversible local or shared dependency -> requires human approval (`pending_approval`).
    - R3: High-risk / destructive / production scope -> permanently blocked (`blocked_by_policy`).
    """
    tool = REMEDIATION_TOOLS.get(action_id)
    if not tool:
        return {
            "allowed": False,
            "risk_level": "R3",
            "gate_decision": "blocked_unknown_tool",
            "approval_status": "rejected",
            "reason": f"Unknown tool '{action_id}' is not in the approved sandbox registry.",
        }
    risk = tool["risk_level"]
    if risk == "R3" or tool["namespace"] != ALLOWED_SANDBOX_NAMESPACE or tool["target_component"] not in ALLOWED_SANDBOX_TARGETS:
        return {
            "allowed": False,
            "risk_level": risk,
            "gate_decision": "blocked_by_policy",
            "approval_status": "rejected",
            "reason": (
                f"Risk level {risk} or namespace '{tool['namespace']}' violates MVP safety boundary "
                f"(only R0-R2 inside '{ALLOWED_SANDBOX_NAMESPACE}' allowed)."
            ),
        }
    if risk == "R0":
        return {
            "allowed": True,
            "risk_level": "R0",
            "gate_decision": "auto_approved_r0",
            "approval_status": "not_required",
            "reason": "R0 read-only action runs automatically without state modification.",
        }
    return {
        "allowed": True,
        "risk_level": risk,
        "gate_decision": "requires_human_approval",
        "approval_status": "pending",
        "reason": f"{risk} action affects '{tool['target_component']}' in '{tool['namespace']}'; requires operator approval.",
    }


def build_action_feature_vector(
    extracted_features: dict[str, float],
    diagnosed_component: str,
    action_id: str,
) -> list[float]:
    """
    Week 5 M3 Feature Engineering:
    Turn `(incident_state + diagnosis + candidate_action)` into an 18-element numerical vector X.
    Never includes the ground-truth scenario_id, active_faults or any post-action outcome.
    """
    p95 = float(extracted_features.get("prom_api_p95_latency_seconds", 0.02))
    p95_ratio = float(extracted_features.get("prom_api_p95_ratio_to_baseline", round(p95 / 0.18, 3)))
    err_5xx = float(extracted_features.get("prom_api_5xx_per_second", 0.0))
    req_rate = float(extracted_features.get("prom_request_rate", 0.2))
    diag_conf = float(extracted_features.get("diagnosis_confidence", 0.8))

    log_db = float(extracted_features.get("log_db_error_present", 0.0))
    log_cache = float(extracted_features.get("log_cache_error_present", 0.0))
    log_500 = float(extracted_features.get("log_api_500_present", 0.0))
    log_slow = float(extracted_features.get("log_slow_route_present", 0.0))

    comp = diagnosed_component.strip().lower()
    diag_is_api = 1.0 if comp == "api" else 0.0
    diag_is_db = 1.0 if comp == "database" else 0.0
    diag_is_cache = 1.0 if comp == "cache" else 0.0

    act_lat = 1.0 if action_id == "disable_api_latency_switch" else 0.0
    act_err = 1.0 if action_id == "clear_api_error_switch" else 0.0
    act_db = 1.0 if action_id == "restore_database_connection" else 0.0
    act_cache = 1.0 if action_id == "restore_cache_connection" else 0.0
    act_query = 1.0 if action_id == "query_health_and_logs" else 0.0

    # Engineered "domain prior": does the log evidence observed BEFORE the action contain a signal that
    # this tool declares it addresses (tool registry `addresses_evidence`)? It never reads the injected
    # fault, active_faults or the outcome. It is still hand-engineered knowledge, so train_week5_outcome_models
    # reports metrics with and without it (ablation).
    evidence_flags = {
        "log_db_error_present": log_db,
        "log_cache_error_present": log_cache,
        "log_api_500_present": log_500,
        "log_slow_route_present": log_slow,
    }
    declared = REMEDIATION_TOOLS.get(action_id, {}).get("addresses_evidence", [])
    alignment = 1.0 if any(evidence_flags.get(flag, 0.0) > 0 for flag in declared) else 0.0

    return [
        p95,
        p95_ratio,
        err_5xx,
        req_rate,
        diag_conf,
        log_db,
        log_cache,
        log_500,
        log_slow,
        diag_is_api,
        diag_is_db,
        diag_is_cache,
        act_lat,
        act_err,
        act_db,
        act_cache,
        act_query,
        alignment,
    ]


def predict_candidate_outcomes(
    extracted_features: dict[str, float],
    diagnosed_component: str,
    candidate_action_ids: list[str],
) -> dict[str, dict[str, Any]]:
    """
    Week 5 M2, M3 & M4:
    Predict `predicted_success_probability` and `predicted_mttr_seconds` for each candidate action.
    Uses the trained scikit-learn LogisticRegression + Ridge models when trained,
    or a cold-start prior before training.
    """
    if ACTIVE_ML_MODEL["trained"] and ACTIVE_ML_MODEL["classifier"] is not None:
        clf: LogisticRegression = ACTIVE_ML_MODEL["classifier"]
        reg: Ridge | None = ACTIVE_ML_MODEL["mttr_regressor"]
        model_version = ACTIVE_ML_MODEL["model_version"]

        X_rows = [
            build_action_feature_vector(extracted_features, diagnosed_component, aid)
            for aid in candidate_action_ids
        ]
        X_mat = np.array(X_rows, dtype=float)
        probs = clf.predict_proba(X_mat)[:, 1]
        mttrs = reg.predict(X_mat) if reg is not None else np.full(len(candidate_action_ids), 5.0)

        results: dict[str, dict[str, Any]] = {}
        for idx, aid in enumerate(candidate_action_ids):
            tool = REMEDIATION_TOOLS.get(aid, {})
            if tool.get("risk_level") == "R3":
                results[aid] = {
                    "action_id": aid,
                    "predicted_success_probability": 0.0,
                    "predicted_mttr_seconds": None,
                    "model_version": model_version,
                }
            else:
                prob = round(float(max(0.01, min(0.99, probs[idx]))), 4)
                est_mttr = round(float(max(1.5, min(30.0, mttrs[idx]))), 2)
                results[aid] = {
                    "action_id": aid,
                    "predicted_success_probability": prob,
                    "predicted_mttr_seconds": est_mttr,
                    "model_version": model_version,
                }
        return results

    # Cold-start prior before `POST /api/models/train` has been called
    results = {}
    for aid in candidate_action_ids:
        tool = REMEDIATION_TOOLS.get(aid, {})
        if tool.get("risk_level") == "R3":
            results[aid] = {
                "action_id": aid,
                "predicted_success_probability": 0.0,
                "predicted_mttr_seconds": None,
                "model_version": "cold-start-prior-v0",
            }
        else:
            vec = build_action_feature_vector(extracted_features, diagnosed_component, aid)
            aligned = vec[-1] > 0.5
            prob = 0.55 if aligned else 0.35
            results[aid] = {
                "action_id": aid,
                "predicted_success_probability": prob,
                "predicted_mttr_seconds": tool.get("base_mttr_seconds", 5.5),
                "model_version": "cold-start-prior-v0",
            }
    return results


def build_ranked_candidates(
    diagnosis: dict[str, Any],
    extracted_features: dict[str, float],
    policy_mode: str = "week5_ml",
    explore_suboptimal: bool = False,
    experience_history: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], str, str]:
    """
    Week 4 M2 + Week 5 M2:
    Generate 4 candidate remediation actions for the diagnosed incident, score them with M3's ML predictor,
    and select a candidate according to `policy_mode` (`week4_naive` vs `week5_ml`).
    """
    comp = diagnosis.get("root_cause", {}).get("component", "api").lower()
    cause_text = diagnosis.get("root_cause", {}).get("cause", "").lower()

    # Determine the 4 candidate tools to propose for this incident
    if comp == "database":
        candidate_ids = [
            "restore_database_connection",
            "restore_cache_connection",
            "query_health_and_logs",
            "drop_and_recreate_public_schema",
        ]
    elif comp == "cache":
        candidate_ids = [
            "restore_cache_connection",
            "restore_database_connection",
            "clear_api_error_switch",
            "query_health_and_logs",
        ]
    elif "latency" in cause_text or "slow" in cause_text or "delay" in cause_text:
        candidate_ids = [
            "disable_api_latency_switch",
            "clear_api_error_switch",
            "restore_cache_connection",
            "query_health_and_logs",
        ]
    else:
        candidate_ids = [
            "clear_api_error_switch",
            "disable_api_latency_switch",
            "restore_database_connection",
            "drop_and_recreate_public_schema",
        ]

    predictions = predict_candidate_outcomes(extracted_features, comp, candidate_ids)
    model_version = next(iter(predictions.values()))["model_version"]

    candidates: list[dict[str, Any]] = []
    for idx, aid in enumerate(candidate_ids, start=1):
        tool = REMEDIATION_TOOLS[aid]
        gate = evaluate_safety_gate(aid)
        pred = predictions[aid]
        candidates.append(
            {
                "action_id": aid,
                "title": tool["title"],
                "target_component": tool["target_component"],
                "namespace": tool["namespace"],
                "risk_level": tool["risk_level"],
                "expected_outcome": tool["expected_outcome"],
                "safety_gate": gate,
                "naive_rank": idx,
                "predicted_success_probability": pred["predicted_success_probability"],
                "predicted_mttr_seconds": pred["predicted_mttr_seconds"],
                "model_version": model_version,
            }
        )

    # Sort safe candidates by ML predicted success probability (descending), then predicted MTTR (ascending)
    safe_candidates = [c for c in candidates if c["safety_gate"]["allowed"]]
    ml_sorted = sorted(
        safe_candidates,
        key=lambda c: (
            c["predicted_success_probability"] or 0.0,
            -(c["predicted_mttr_seconds"] or 99.0),
        ),
        reverse=True,
    )
    for rank_idx, c in enumerate(ml_sorted, start=1):
        c["ml_rank"] = rank_idx
    for c in candidates:
        if "ml_rank" not in c:
            c["ml_rank"] = 99

    if policy_mode == "week6_ucb":
        from week6_7 import select_ucb_candidate

        chosen_id, scores = select_ucb_candidate(candidates, experience_history or [])
        scores_by_id = {item["action_id"]: item for item in scores}
        for candidate in candidates:
            item = scores_by_id.get(candidate["action_id"])
            if item:
                candidate["ucb_score"] = item["ucb_score"]
                candidate["experience_count"] = item["trials"]
                candidate["experience_success_rate"] = item["empirical_success_rate"]
                candidate["exploration_choice"] = item["exploration"]
    elif policy_mode == "week7_llm_only":
        from week6_7 import select_llm_candidate

        chosen_id = select_llm_candidate(candidates, diagnosis)
    elif explore_suboptimal and len(safe_candidates) >= 2:
        # Used during training/baseline data collection so the dataset includes both successes and failures (Week 4 M3 class-imbalance requirement)
        chosen_id = safe_candidates[1]["action_id"]
    elif policy_mode == "week4_naive":
        # Naive baseline: pick first safe candidate in static heuristic list
        chosen_id = safe_candidates[0]["action_id"]
    else:
        # Week 5 ML-calibrated policy: pick candidate with highest predicted success probability
        chosen_id = ml_sorted[0]["action_id"]

    return candidates, chosen_id, model_version


class ProbeUnavailable(RuntimeError):
    """Raised when the service cannot probe itself over HTTP (verification becomes inconclusive)."""


def _http_get(path: str, timeout: float = 15.0) -> tuple[int, float]:
    started = time.perf_counter()
    request = Request(f"{SELF_BASE_URL}{path}", headers={"X-Demo-Token": SELF_DEMO_TOKEN})
    try:
        with urlopen(request, timeout=timeout) as response:
            response.read()
            status = response.status
    except HTTPError as error:
        status = error.code
    except (URLError, TimeoutError, OSError) as error:
        raise ProbeUnavailable(str(error)) from error
    return status, time.perf_counter() - started


def probe_service(count: int, path: str = "/api/summary") -> list[tuple[int, float]]:
    """Send paced real HTTP requests and return (status, seconds).

    A burst of 10 concurrent requests overloaded the small local Compose stack,
    making healthy responses appear slower than the recovery SLO. Serial probes
    sample recovery without creating that artificial load.
    """
    probes: list[tuple[int, float]] = []
    for index in range(count):
        probes.append(_http_get(path))
        if index + 1 < count:
            time.sleep(0.1)
    return probes


def seconds_since_incident_start(database_url: str, run_id: str, fallback_started: float) -> float:
    """Measured MTTR basis: wall-clock seconds from incident creation to now."""
    try:
        with psycopg.connect(database_url, connect_timeout=2) as connection:
            row = connection.execute(
                "SELECT EXTRACT(EPOCH FROM (NOW() - created_at)) FROM incidents "
                "WHERE run_id = %s ORDER BY id DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        if row and row[0] is not None:
            return max(0.0, float(row[0]))
    except Exception:
        pass
    return max(0.0, time.perf_counter() - fallback_started)


def run_recovery_verification(
    database_url: str,
    loki_url: str,
    run_id: str,
    action_id: str,
    started_monotonic: float,
) -> dict[str, Any]:
    """
    Week 4 recovery verification using REAL HTTP requests against this service:
      1. GET /health returns 200.
      2. HTTP 5xx rate < 1% across 20 real GET /api/summary requests.
      3. p95 latency of those requests <= 216ms (within 20% of the 180ms baseline).
    If the service cannot be probed at all the outcome is `inconclusive` (never invented).
    MTTR is measured: seconds from incident creation to a passing verification.
    """
    total = 20
    try:
        probes = probe_service(total)
        health_status, _ = _http_get("/health")
    except ProbeUnavailable as error:
        record_app_log(
            database_url=database_url,
            loki_url=loki_url,
            level="WARN",
            component="api",
            evidence_id="log-verification-unavailable",
            message=f"Recovery verification ({action_id}) inconclusive: service not reachable for probing: {error}",
            route="/api/remediation/verify",
            run_id=run_id,
        )
        return {
            "verification_version": "recovery-v2-paced",
            "check_name": "20_real_http_probes",
            "synthetic_requests_run": 0,
            "successful_requests": 0,
            "http_5xx_count": 0,
            "error_rate_ratio": None,
            "measured_p95_latency_seconds": None,
            "baseline_p95_threshold_seconds": 0.216,
            "health_endpoint_passed": False,
            "verification_passed": False,
            "outcome_status": "inconclusive",
            "actual_mttr_seconds": None,
            "reason": f"probe_unavailable: {error}",
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }

    statuses = [status for status, _ in probes]
    latencies = sorted(seconds for _, seconds in probes)
    success_2xx = sum(1 for status in statuses if 200 <= status < 300)
    errors_5xx = sum(1 for status in statuses if 500 <= status < 600)
    p95_lat = latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))]
    error_rate = errors_5xx / total
    health_ok = health_status == 200
    verification_passed = bool(health_ok and p95_lat <= 0.216 and error_rate < 0.01)

    actual_mttr = (
        round(seconds_since_incident_start(database_url, run_id, started_monotonic), 2)
        if verification_passed
        else None
    )
    status: Literal["success", "failure", "inconclusive"] = "success" if verification_passed else "failure"
    record_app_log(
        database_url=database_url,
        loki_url=loki_url,
        level="INFO" if verification_passed else "WARN",
        component="api",
        evidence_id="log-verification-pass" if verification_passed else "log-verification-fail",
        message=(
            f"Recovery verification ({action_id}): status={status}, "
            f"probes={success_2xx}/{total} OK, p95={p95_lat*1000:.1f}ms, 5xx_rate={error_rate*100:.1f}%, health={health_status}"
        ),
        route="/api/remediation/verify",
        run_id=run_id,
    )
    return {
        "verification_version": "recovery-v2-paced",
        "check_name": "20_real_http_probes",
        "synthetic_requests_run": total,
        "successful_requests": success_2xx,
        "http_5xx_count": errors_5xx,
        "error_rate_ratio": round(error_rate, 4),
        "measured_p95_latency_seconds": round(p95_lat, 4),
        "baseline_p95_threshold_seconds": 0.216,
        "health_endpoint_passed": health_ok,
        "verification_passed": verification_passed,
        "outcome_status": status,
        "actual_mttr_seconds": actual_mttr,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def propose_remediation_for_run(
    database_url: str,
    prometheus_url: str,
    loki_url: str,
    run_id: str | None = None,
    policy_mode: str = "week5_ml",
    use_live_llm: bool = True,
    explore_suboptimal: bool = False,
    actor: str = "operator-k",
) -> dict[str, Any]:
    """Run diagnosis (if needed) and generate 4 ranked remediation candidates with Safety Gate & ML predictions."""
    diag_bundle = execute_diagnosis_pipeline(
        database_url=database_url,
        prometheus_url=prometheus_url,
        loki_url=loki_url,
        run_id=run_id,
        use_live_llm=use_live_llm,
    )
    diagnosis = diag_bundle["diagnosis"]
    extracted_features = diag_bundle["extracted_features"]
    effective_run_id = diagnosis["run_id"]
    gt_scenario = diag_bundle["evaluation"]["scenario_id_ground_truth"]

    experience_history = []
    if policy_mode == "week6_ucb":
        from week6_7 import load_action_experiences

        diagnosed_component = diagnosis.get("root_cause", {}).get("component", "api").lower()
        experience_history = load_action_experiences(database_url, diagnosed_component)

    candidates, chosen_action_id, model_version = build_ranked_candidates(
        diagnosis=diagnosis,
        extracted_features=extracted_features,
        policy_mode=policy_mode,
        explore_suboptimal=explore_suboptimal,
        experience_history=experience_history,
    )
    chosen_cand = next(c for c in candidates if c["action_id"] == chosen_action_id)
    remediation_id = f"rem-{uuid.uuid4().hex[:8]}"

    with psycopg.connect(database_url) as connection:
        connection.execute(
            "INSERT INTO remediation_runs (remediation_id, run_id, diagnosis_id, scenario_id_ground_truth, "
            "policy_mode, candidates_json, chosen_action_id, risk_level, approval_status, execution_status, "
            "predicted_success_prob, predicted_mttr_seconds, outcome_status, features_json, diagnosed_component) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending', %s, %s)",
            (
                remediation_id,
                effective_run_id,
                diagnosis["diagnosis_id"],
                gt_scenario,
                policy_mode,
                Jsonb(candidates),
                chosen_action_id,
                chosen_cand["risk_level"],
                chosen_cand["safety_gate"]["approval_status"],
                "awaiting_execution",
                chosen_cand["predicted_success_probability"],
                chosen_cand["predicted_mttr_seconds"],
                Jsonb(extracted_features),
                diagnosis["root_cause"]["component"],
            ),
        )

    log_audit_event(
        database_url=database_url,
        run_id=effective_run_id,
        remediation_id=remediation_id,
        event_stage="candidates_proposed",
        actor=actor,
        policy_version=f"{policy_mode}:{model_version}",
        details={
            "diagnosis_id": diagnosis["diagnosis_id"],
            "diagnosed_component": diagnosis["root_cause"]["component"],
            "chosen_action_id": chosen_action_id,
            "risk_level": chosen_cand["risk_level"],
            "predicted_success_probability": chosen_cand["predicted_success_probability"],
            "predicted_mttr_seconds": chosen_cand["predicted_mttr_seconds"],
        },
    )

    return {
        "remediation_id": remediation_id,
        "run_id": effective_run_id,
        "policy_mode": policy_mode,
        "model_version": model_version,
        "experience_count_for_context": len(experience_history),
        "diagnosis": diagnosis,
        "extracted_features": extracted_features,
        "candidates": candidates,
        "recommended_action": chosen_cand,
    }


def execute_and_verify_remediation(
    database_url: str,
    loki_url: str,
    remediation_id: str,
    override_action_id: str | None = None,
    approve_human_gate: bool = True,
    actor: str = "operator-k",
) -> dict[str, Any]:
    """
    Execute a proposed remediation action through the R0-R3 Safety Gate,
    run the 20-request recovery verification probe, compute actual MTTR,
    log Predicted-vs-Chosen pairs (`prediction_logs`), and save the labeled `experience_records` row.
    """
    started_mono = time.perf_counter()
    with psycopg.connect(database_url) as connection:
        row = connection.execute(
            "SELECT run_id, diagnosis_id, scenario_id_ground_truth, policy_mode, candidates_json, "
            "chosen_action_id, features_json, diagnosed_component, execution_status "
            "FROM remediation_runs WHERE remediation_id = %s",
            (remediation_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Remediation run {remediation_id} not found")

    run_id, diagnosis_id, gt_scenario, policy_mode, candidates, chosen_action_id, features_dict, diag_comp, exec_state = row
    if exec_state != "awaiting_execution":
        raise HTTPException(
            status_code=409,
            detail=f"Remediation {remediation_id} is already '{exec_state}'; propose a new remediation instead of re-executing.",
        )
    action_id = override_action_id or chosen_action_id
    gate = evaluate_safety_gate(action_id)
    tool = REMEDIATION_TOOLS.get(action_id, {})

    cand_obj = next((c for c in candidates if c["action_id"] == action_id), None)
    pred_prob = cand_obj["predicted_success_probability"] if cand_obj else 0.0
    pred_mttr = cand_obj["predicted_mttr_seconds"] if cand_obj else None
    model_ver = cand_obj.get("model_version", ACTIVE_ML_MODEL["model_version"]) if cand_obj else ACTIVE_ML_MODEL["model_version"]

    # 1. Check R3 / Policy Block
    if not gate["allowed"]:
        log_audit_event(
            database_url,
            run_id,
            remediation_id,
            "safety_gate_blocked",
            actor,
            f"{policy_mode}:{model_ver}",
            {"action_id": action_id, "risk_level": gate["risk_level"], "reason": gate["reason"]},
        )
        return {
            "remediation_id": remediation_id,
            "run_id": run_id,
            "action_id": action_id,
            "safety_gate": gate,
            "execution_status": "blocked_by_safety_gate",
            "outcome_status": "not_executed",
            "verification": None,
        }

    # 2. Check R1 / R2 Human Approval Gate
    if gate["risk_level"] in {"R1", "R2"} and not approve_human_gate:
        log_audit_event(
            database_url,
            run_id,
            remediation_id,
            "human_approval_rejected",
            actor,
            f"{policy_mode}:{model_ver}",
            {"action_id": action_id, "risk_level": gate["risk_level"]},
        )
        return {
            "remediation_id": remediation_id,
            "run_id": run_id,
            "action_id": action_id,
            "safety_gate": gate,
            "execution_status": "rejected_by_operator",
            "outcome_status": "not_executed",
            "verification": None,
        }

    approval_final = "not_required" if gate["risk_level"] == "R0" else "approved"
    log_audit_event(
        database_url,
        run_id,
        remediation_id,
        "action_approved_and_executing",
        actor,
        f"{policy_mode}:{model_ver}",
        {
            "action_id": action_id,
            "risk_level": gate["risk_level"],
            "approval_status": approval_final,
            "namespace": tool.get("namespace"),
            "predicted_success_probability": pred_prob,
            "predicted_mttr_seconds": pred_mttr,
        },
    )

    # Atomically claim this proposal so it can only ever be executed once.
    with psycopg.connect(database_url) as connection:
        claimed = connection.execute(
            "UPDATE remediation_runs SET execution_status = 'executing' "
            "WHERE remediation_id = %s AND execution_status = 'awaiting_execution' RETURNING 1",
            (remediation_id,),
        ).fetchone()
    if not claimed:
        raise HTTPException(status_code=409, detail=f"Remediation {remediation_id} is already being executed.")

    try:
        # 3. Execute Sandbox Tool Action
        clears_fault = tool.get("clears_fault")
        if clears_fault and clears_fault in active_faults:
            active_faults.discard(clears_fault)
            active_scenario_runs.pop(clears_fault, None)
            RECENT_REQUEST_SAMPLES.clear()
            with psycopg.connect(database_url) as connection:
                connection.execute(
                    "INSERT INTO incident_events (scenario_id, event_type, details) VALUES (%s, 'cleared', %s)",
                    (
                        clears_fault,
                        Jsonb(
                            {
                                "source": "autonomous_remediation",
                                "remediation_id": remediation_id,
                                "action_id": action_id,
                                "actor": actor,
                            }
                        ),
                    ),
                )

        # 4. Run 20-Probe Recovery Verification Check
        verification = run_recovery_verification(
            database_url=database_url,
            loki_url=loki_url,
            run_id=run_id,
            action_id=action_id,
            started_monotonic=started_mono,
        )
    except Exception:
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "UPDATE remediation_runs SET execution_status = 'error', outcome_status = 'inconclusive', "
                "completed_at = NOW() WHERE remediation_id = %s",
                (remediation_id,),
            )
        raise

    outcome_status = verification["outcome_status"]
    actual_mttr = verification["actual_mttr_seconds"]

    # If verification succeeded, mark incident as resolved in PostgreSQL
    if outcome_status == "success":
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "UPDATE incidents SET status = 'resolved', resolved_at = NOW(), updated_at = NOW() WHERE run_id = %s",
                (run_id,),
            )

    # 5. Build and store schema-valid Experience Record (`schemas/experience-record.schema.json`)
    signals_array = [
        {"name": k, "value": float(v), "unit": "metric"}
        for k, v in (features_dict or {}).items()
    ]
    if not signals_array:
        signals_array = [{"name": "prom_api_up", "value": 1.0, "unit": "ratio"}]

    diag_correct = (
        (diag_comp == "database" and gt_scenario == "database_unavailable")
        or (diag_comp == "cache" and gt_scenario == "cache_unavailable")
        or (diag_comp == "api" and gt_scenario in {"api_latency", "api_error_spike"})
    )

    experience_record = {
        "experience_id": f"exp-{remediation_id}",
        "run_id": run_id,
        "scenario_id": gt_scenario,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "features": {
            "service": "api",
            "signals": signals_array,
            "diagnosis_id": diagnosis_id,
        },
        "chosen_action": {
            "action_id": action_id,
            "risk_level": gate["risk_level"],
            "approval_status": approval_final,
            "policy_version": f"{policy_mode}:{model_ver}",
            "predicted_success_probability": pred_prob,
        },
        "outcome": {
            "status": outcome_status,
            "recovery_time_seconds": actual_mttr,
            "diagnosis_correct": bool(diag_correct),
            "notes": (
                f"Executed {action_id} ({gate['risk_level']}) in {ALLOWED_SANDBOX_NAMESPACE}. "
                f"Verification passed={verification['verification_passed']}, MTTR={actual_mttr}s."
            ),
        },
    }

    with psycopg.connect(database_url) as connection:
        connection.execute(
            "UPDATE remediation_runs SET chosen_action_id = %s, risk_level = %s, approval_status = %s, "
            "execution_status = 'completed', predicted_success_prob = %s, predicted_mttr_seconds = %s, "
            "verification_json = %s, outcome_status = %s, actual_mttr_seconds = %s, completed_at = NOW() "
            "WHERE remediation_id = %s",
            (
                action_id,
                gate["risk_level"],
                approval_final,
                pred_prob,
                pred_mttr,
                Jsonb(verification),
                outcome_status,
                actual_mttr,
                remediation_id,
            ),
        )
        connection.execute(
            "INSERT INTO experience_records (run_id, scenario_id, record) VALUES (%s, %s, %s)",
            (run_id, gt_scenario, Jsonb(experience_record)),
        )
        # 6. Store Predicted-vs-Chosen Pairs in `prediction_logs` (Week 5 M4 requirement)
        for cand in candidates:
            was_chosen = cand["action_id"] == action_id
            connection.execute(
                "INSERT INTO prediction_logs (run_id, remediation_id, model_version, candidate_action_id, "
                "was_chosen, predicted_success_prob, predicted_mttr_seconds, actual_outcome_status, actual_mttr_seconds) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    run_id,
                    remediation_id,
                    model_ver,
                    cand["action_id"],
                    was_chosen,
                    float(cand.get("predicted_success_probability") or 0.0),
                    cand.get("predicted_mttr_seconds"),
                    outcome_status if was_chosen else None,
                    actual_mttr if was_chosen else None,
                ),
            )

    log_audit_event(
        database_url,
        run_id,
        remediation_id,
        "verification_completed",
        actor,
        f"{policy_mode}:{model_ver}",
        {
            "action_id": action_id,
            "outcome_status": outcome_status,
            "actual_mttr_seconds": actual_mttr,
            "verification_passed": verification["verification_passed"],
        },
    )

    return {
        "remediation_id": remediation_id,
        "run_id": run_id,
        "action_id": action_id,
        "risk_level": gate["risk_level"],
        "approval_status": approval_final,
        "predicted_success_probability": pred_prob,
        "predicted_mttr_seconds": pred_mttr,
        "outcome_status": outcome_status,
        "actual_mttr_seconds": actual_mttr,
        "verification": verification,
        "experience_record": experience_record,
    }


def _fit_classifier(X: np.ndarray, y: np.ndarray) -> LogisticRegression:
    clf = LogisticRegression(class_weight="balanced", C=1.5, max_iter=500, random_state=42)
    clf.fit(X, y)
    return clf


def _stratified_folds(y: np.ndarray, k: int, seed: int = 42) -> list[tuple[np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(seed)
    fold_of = np.zeros(len(y), dtype=int)
    for label in (0, 1):
        idx = np.where(y == label)[0]
        rng.shuffle(idx)
        for pos, i in enumerate(idx):
            fold_of[i] = pos % k
    all_idx = np.arange(len(y))
    return [(all_idx[fold_of != f], all_idx[fold_of == f]) for f in range(k)]


def _group_folds(groups: list[str]) -> list[tuple[np.ndarray, np.ndarray]]:
    arr = np.array(groups)
    all_idx = np.arange(len(arr))
    return [(all_idx[arr != g], all_idx[arr == g]) for g in sorted(set(groups))]


def _classification_metrics(y: np.ndarray, probs: np.ndarray) -> dict[str, Any]:
    n = len(y)
    preds = (probs >= 0.5).astype(int)
    both = len(set(y.tolist())) > 1
    bins: list[list[tuple[float, float]]] = [[] for _ in range(5)]
    for p_val, y_val in zip(probs, y):
        bins[min(4, max(0, int(float(p_val) * 5)))].append((float(p_val), float(y_val)))
    curve: list[dict[str, Any]] = []
    ece = 0.0
    for i, items in enumerate(bins):
        cnt = len(items)
        mean_p = round(sum(x[0] for x in items) / cnt, 4) if cnt else None
        emp = round(sum(x[1] for x in items) / cnt, 4) if cnt else None
        gap = round(abs(mean_p - emp), 4) if cnt else None
        if cnt:
            ece += (cnt / n) * gap
        curve.append({
            "bin": f"{i/5:.1f} - {(i+1)/5:.1f}", "count": cnt, "mean_predicted_prob": mean_p,
            "actual_success_rate": emp, "calibration_gap": gap,
        })
    return {
        "n": n,
        "accuracy": round(float(np.mean(preds == y)), 4),
        "precision": round(float(precision_score(y, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y, probs)), 4) if both else None,
        "brier_score": round(float(brier_score_loss(y, probs)), 4),
        "expected_calibration_error": round(ece, 4),
        "calibration_curve": curve,
    }


def _out_of_fold_metrics(
    X: np.ndarray, y: np.ndarray, folds: list[tuple[np.ndarray, np.ndarray]]
) -> dict[str, Any] | None:
    probs = np.full(len(y), np.nan)
    for train_idx, test_idx in folds:
        if len(test_idx) == 0 or len(set(y[train_idx].tolist())) < 2:
            continue
        probs[test_idx] = _fit_classifier(X[train_idx], y[train_idx]).predict_proba(X[test_idx])[:, 1]
    mask = ~np.isnan(probs)
    if mask.sum() < 2:
        return None
    return _classification_metrics(y[mask], probs[mask])


def _model_params(clf: Any, reg: Any) -> dict[str, Any]:
    return {
        "feature_names": FEATURE_NAMES,
        "clf_coef": [float(c) for c in clf.coef_[0]],
        "clf_intercept": [float(c) for c in clf.intercept_],
        "reg_coef": [float(c) for c in reg.coef_] if reg is not None else None,
        "reg_intercept": float(reg.intercept_) if reg is not None else None,
    }


def restore_latest_model(database_url: str) -> bool:
    """Rebuild the trained predictor from JSON coefficients stored in Postgres (no pickle)."""
    try:
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT model_version, metrics_json, params_json FROM ml_model_registry "
                "WHERE params_json IS NOT NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row or row[2]["feature_names"] != FEATURE_NAMES:
            return False
        version, metrics, params = row
        clf = LogisticRegression()
        clf.classes_ = np.array([0, 1])
        clf.coef_ = np.array([params["clf_coef"]], dtype=float)
        clf.intercept_ = np.array(params["clf_intercept"], dtype=float)
        clf.n_features_in_ = len(FEATURE_NAMES)
        reg = None
        if params.get("reg_coef") is not None:
            reg = Ridge()
            reg.coef_ = np.array(params["reg_coef"], dtype=float)
            reg.intercept_ = float(params["reg_intercept"])
            reg.n_features_in_ = len(FEATURE_NAMES)
        clf.predict_proba(np.zeros((1, len(FEATURE_NAMES))))  # smoke-test the restored model
        ACTIVE_ML_MODEL.update(
            trained=True, model_version=version, classifier=clf, mttr_regressor=reg, metrics=metrics
        )
        return True
    except Exception:
        return False


def train_week5_outcome_models(database_url: str) -> dict[str, Any]:
    """
    Week 5 M3 & M4: fit LogisticRegression (class_weight="balanced") + Ridge MTTR regressor on executed
    remediation runs. Reported metrics are HELD-OUT (out-of-fold), never computed on the training data alone:
      * headline keys (accuracy, roc_auc, brier_score, calibration_curve, ...) = stratified k-fold out-of-fold
      * strict_leave_one_scenario_out = every fault scenario held out in turn (does it generalise?)
      * ablation_without_evidence_match_feature = same evaluation with the engineered prior removed
      * train_set_metrics = in-sample numbers, kept only for comparison and labelled as such
    The model is persisted as JSON coefficients in Postgres (ml_model_registry.params_json).
    """
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            "SELECT remediation_id, chosen_action_id, outcome_status, actual_mttr_seconds, "
            "features_json, diagnosed_component, scenario_id_ground_truth "
            "FROM remediation_runs WHERE outcome_status IN ('success', 'failure') "
            "AND verification_json->>'verification_version' = 'recovery-v2-paced' ORDER BY id ASC"
        ).fetchall()

    if len(rows) < 6:
        raise HTTPException(
            status_code=400,
            detail=f"Need at least 6 completed remediation runs (with both success and failure examples) to train Week 5 ML models; currently have {len(rows)}.",
        )

    X_list: list[list[float]] = []
    y_list: list[int] = []
    groups: list[str] = []
    X_mttr: list[list[float]] = []
    y_mttr: list[float] = []
    for _, action_id, status, mttr, feat_dict, diag_comp, scenario in rows:
        vec = build_action_feature_vector(feat_dict or {}, diag_comp or "api", action_id)
        label = 1 if status == "success" else 0
        X_list.append(vec)
        y_list.append(label)
        groups.append(scenario)  # used ONLY to build evaluation folds, never as a feature
        if label == 1 and mttr is not None:
            X_mttr.append(vec)
            y_mttr.append(float(mttr))

    X_arr = np.array(X_list, dtype=float)
    y_arr = np.array(y_list, dtype=int)
    n_total = len(y_arr)
    n_pos = int(np.sum(y_arr == 1))
    n_neg = int(np.sum(y_arr == 0))
    if n_pos == 0 or n_neg == 0:
        raise HTTPException(
            status_code=400,
            detail="Training set must contain at least one 'success' and one 'failure' outcome to fit LogisticRegression.",
        )

    k = min(5, n_pos, n_neg)
    strat_folds = _stratified_folds(y_arr, k) if k >= 2 else []
    scen_folds = _group_folds(groups)
    X_ablate = X_arr[:, :-1]

    held_out = _out_of_fold_metrics(X_arr, y_arr, strat_folds) if strat_folds else None
    strict = _out_of_fold_metrics(X_arr, y_arr, scen_folds)
    ablation = {
        "stratified_kfold": _out_of_fold_metrics(X_ablate, y_arr, strat_folds) if strat_folds else None,
        "leave_one_scenario_out": _out_of_fold_metrics(X_ablate, y_arr, scen_folds),
    }

    clf = _fit_classifier(X_arr, y_arr)
    mttr_reg = None
    if len(X_mttr) >= 2:
        mttr_reg = Ridge(alpha=1.0)
        mttr_reg.fit(np.array(X_mttr, dtype=float), np.array(y_mttr, dtype=float))
    train_metrics = _classification_metrics(y_arr, clf.predict_proba(X_arr)[:, 1])
    headline = held_out or train_metrics

    coef_list = sorted(
        [{"feature": name, "coefficient": round(float(c), 4)} for name, c in zip(FEATURE_NAMES, clf.coef_[0])],
        key=lambda x: abs(x["coefficient"]),
        reverse=True,
    )
    model_version = f"logreg-ridge-v2 (N={n_total})"
    metrics_summary = {
        "model_version": model_version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": n_total,
        "class_balance": {
            "success_count": n_pos,
            "failure_count": n_neg,
            "success_ratio": round(n_pos / n_total, 4),
            "balanced_weight_success": round(n_total / (2.0 * n_pos), 3),
            "balanced_weight_failure": round(n_total / (2.0 * n_neg), 3),
        },
        "evaluation_method": (
            f"stratified_{k}fold_out_of_fold" if held_out else "train_set_only (too few samples for k-fold)"
        ),
        "evaluation_note": (
            "Scripted scenarios repeat near-identical feature vectors, so k-fold is optimistic; "
            "strict_leave_one_scenario_out is the honest generalisation test."
        ),
        "accuracy": headline["accuracy"],
        "precision": headline["precision"],
        "recall": headline["recall"],
        "f1_score": headline["f1_score"],
        "roc_auc": headline["roc_auc"],
        "brier_score": headline["brier_score"],
        "expected_calibration_error": headline["expected_calibration_error"],
        "calibration_curve": headline["calibration_curve"],
        "strict_leave_one_scenario_out": strict,
        "ablation_without_evidence_match_feature": ablation,
        "train_set_metrics": {key: train_metrics[key] for key in ("accuracy", "roc_auc", "brier_score")},
        "top_feature_coefficients": coef_list[:6],
    }

    ACTIVE_ML_MODEL.update(
        trained=True, model_version=model_version, classifier=clf, mttr_regressor=mttr_reg, metrics=metrics_summary
    )
    with psycopg.connect(database_url) as connection:
        connection.execute(
            "INSERT INTO ml_model_registry (model_version, metrics_json, params_json) VALUES (%s, %s, %s)",
            (model_version, Jsonb(metrics_summary), Jsonb(_model_params(clf, mttr_reg))),
        )
    return metrics_summary


def compute_week4_5_summary(database_url: str) -> dict[str, Any]:
    """Compile comprehensive Week 4 ('Before' baseline, class balance, audit log) and Week 5 (ML predictor, calibration, 'After' comparison) summary."""
    with psycopg.connect(database_url) as connection:
        rem_rows = connection.execute(
            "SELECT remediation_id, run_id, scenario_id_ground_truth, policy_mode, chosen_action_id, "
            "risk_level, approval_status, predicted_success_prob, predicted_mttr_seconds, "
            "outcome_status, actual_mttr_seconds, created_at "
            "FROM remediation_runs WHERE verification_json->>'verification_version' = 'recovery-v2-paced' "
            "ORDER BY id DESC LIMIT 100"
        ).fetchall()
        audit_rows = connection.execute(
            "SELECT id, run_id, remediation_id, event_stage, actor, policy_version, details_json, occurred_at "
            "FROM audit_logs ORDER BY id DESC LIMIT 30"
        ).fetchall()

    total_runs = len(rem_rows)
    success_runs = [r for r in rem_rows if r[9] == "success"]
    failure_runs = [r for r in rem_rows if r[9] == "failure"]
    inconclusive_runs = [r for r in rem_rows if r[9] == "inconclusive"]
    not_executed_runs = [r for r in rem_rows if r[9] in {"pending"}]

    naive_runs = [r for r in rem_rows if r[3] == "week4_naive" and r[9] in {"success", "failure"}]
    ml_runs = [r for r in rem_rows if r[3] == "week5_ml" and r[9] in {"success", "failure"}]
    exploration_runs = [r for r in rem_rows if r[3] == "exploration" and r[9] in {"success", "failure"}]

    def summarize_group(group):
        if not group:
            return {"count": 0, "success_rate": None, "wilson_95_ci": [0.0, 1.0], "mean_mttr_seconds": None}
        succ = sum(1 for r in group if r[9] == "success")
        mttrs = [float(r[10]) for r in group if r[9] == "success" and r[10] is not None]
        ci_l, ci_h = wilson_95_confidence_interval(succ, len(group))
        return {
            "count": len(group),
            "success_rate": round(succ / len(group), 4),
            "wilson_95_ci": [ci_l, ci_h],
            "mean_mttr_seconds": round(sum(mttrs) / len(mttrs), 2) if mttrs else None,
        }

    return {
        "total_remediation_runs": total_runs,
        "class_imbalance": {
            "success_count": len(success_runs),
            "failure_count": len(failure_runs),
            "inconclusive_count": len(inconclusive_runs),
            "proposed_not_executed_count": len(not_executed_runs),
            "positive_class_ratio": round(len(success_runs) / max(1, len(success_runs) + len(failure_runs)), 4)
            if (success_runs or failure_runs)
            else None,
        },
        "week4_naive_baseline": summarize_group(naive_runs),
        "week5_ml_guided": summarize_group(ml_runs),
        "exploration_runs_excluded_from_baseline": summarize_group(exploration_runs),
        "ml_model": ACTIVE_ML_MODEL["metrics"] if ACTIVE_ML_MODEL["trained"] else {"trained": False, "model_version": "untrained-heuristic-v0"},
        "recent_remediations": [
            {
                "remediation_id": r[0],
                "run_id": r[1],
                "scenario_id": r[2],
                "policy_mode": r[3],
                "chosen_action_id": r[4],
                "risk_level": r[5],
                "approval_status": r[6],
                "predicted_success_prob": r[7],
                "predicted_mttr_seconds": r[8],
                "outcome_status": r[9],
                "actual_mttr_seconds": r[10],
                "created_at": r[11].isoformat() if r[11] else None,
            }
            for r in rem_rows[:15]
        ],
        "recent_audit_logs": [
            {
                "id": a[0],
                "run_id": a[1],
                "remediation_id": a[2],
                "event_stage": a[3],
                "actor": a[4],
                "policy_version": a[5],
                "details": a[6],
                "occurred_at": a[7].isoformat() if a[7] else None,
            }
            for a in audit_rows[:15]
        ],
    }


def inject_scenario_with_telemetry(
    database_url: str,
    loki_url: str,
    scenario: str,
    actor: str = "suite-runner",
) -> str:
    """Reset fault state, inject `scenario`, then send REAL requests so the app itself produces the metrics and logs."""
    active_faults.clear()
    active_scenario_runs.clear()
    RECENT_LOGS.clear()
    RECENT_REQUEST_SAMPLES.clear()

    run_id = f"run-{scenario.replace('_', '-')}-{uuid.uuid4().hex[:8]}"
    active_faults.add(scenario)
    active_scenario_runs[scenario] = run_id

    with psycopg.connect(database_url) as connection:
        connection.execute(
            "INSERT INTO incident_events (scenario_id, event_type, details) VALUES (%s, 'injected', %s)",
            (scenario, Jsonb({"source": "week4_5_suite", "run_id": run_id, "actor": actor})),
        )
        connection.execute(
            "INSERT INTO incidents (run_id, scenario_id, description, status, actor, reason) "
            "VALUES (%s, %s, %s, 'open', %s, 'week4_5_automated_suite')",
            (run_id, scenario, f"Automated scenario run: {scenario}", actor),
        )
    try:
        probe_service(6)  # real traffic hits the faulty handler, which emits its own metrics and logs
    except ProbeUnavailable:
        pass
    return run_id


def install_week4_5(
    app: FastAPI,
    database_url: str,
    demo_token: str,
    prometheus_url: str,
    loki_url: str,
) -> None:
    def verify_demo_token(x_demo_token: str = Header(default="")) -> str:
        if x_demo_token != demo_token:
            raise HTTPException(status_code=401, detail="Missing or invalid demo token")
        return "local-demo-user"

    @app.get("/api/tools")
    @app.get("/api/v1/tools")
    def list_remediation_tools(_user: str = Depends(verify_demo_token)):
        return {
            "sandbox_namespace": ALLOWED_SANDBOX_NAMESPACE,
            "allowed_targets": sorted(ALLOWED_SANDBOX_TARGETS),
            "tools": list(REMEDIATION_TOOLS.values()),
        }

    @app.post("/api/remediation/propose")
    @app.post("/api/v1/remediation/propose")
    def propose_remediation(
        payload: ProposeRequest = ProposeRequest(),
        user: str = Depends(verify_demo_token),
    ):
        return propose_remediation_for_run(
            database_url=database_url,
            prometheus_url=prometheus_url,
            loki_url=loki_url,
            run_id=payload.run_id,
            policy_mode=payload.policy_mode,
            use_live_llm=payload.use_live_llm,
            actor=user,
        )

    @app.post("/api/remediation/execute")
    @app.post("/api/v1/remediation/execute")
    def execute_remediation(
        payload: ExecuteRemediationRequest,
        user: str = Depends(verify_demo_token),
    ):
        return execute_and_verify_remediation(
            database_url=database_url,
            loki_url=loki_url,
            remediation_id=payload.remediation_id,
            override_action_id=payload.action_id,
            approve_human_gate=payload.approve_human_gate,
            actor=payload.actor or user,
        )

    @app.post("/api/predict")
    @app.post("/api/v1/predict")
    def predict_outcomes_endpoint(
        payload: PredictOutcomeRequest,
        _user: str = Depends(verify_demo_token),
    ):
        preds = predict_candidate_outcomes(
            extracted_features=payload.extracted_features,
            diagnosed_component=payload.diagnosed_component,
            candidate_action_ids=payload.candidate_actions,
        )
        return {
            "model_version": ACTIVE_ML_MODEL["model_version"],
            "trained": ACTIVE_ML_MODEL["trained"],
            "predictions": list(preds.values()),
        }

    @app.post("/api/models/train")
    @app.post("/api/v1/models/train")
    def train_models_endpoint(_user: str = Depends(verify_demo_token)):
        return train_week5_outcome_models(database_url)

    @app.get("/api/evaluation/week4-5")
    @app.get("/api/v1/evaluation/week4-5")
    def get_week4_5_evaluation(_user: str = Depends(verify_demo_token)):
        return compute_week4_5_summary(database_url)

    @app.post("/api/evaluation/run-week4-5-suite")
    @app.post("/api/v1/evaluation/run-week4-5-suite")
    def run_week4_5_full_suite(
        payload: SuiteSimulationRequest = SuiteSimulationRequest(),
        user: str = Depends(verify_demo_token),
    ):
        """
        One-click Week 4 + Week 5 Complete Experiment & Training Loop:
        1. Runs Week 4 'Before' Baseline (12 runs across all 4 fault scenarios, mixing optimal and naive suboptimal candidate choices so both 'success' and 'failure' outcomes are logged).
        2. Trains Week 5 scikit-learn LogisticRegression (balanced class weights) + Ridge MTTR regressor on those labeled experience records.
        3. Runs Week 5 'After' ML-Guided Policy (12 runs across all 4 fault scenarios using the trained model's predicted probabilities).
        4. Clears all faults and returns the complete Week 4 vs Week 5 comparison and model calibration summary!
        """
        scenarios = ["api_latency", "database_unavailable", "cache_unavailable", "api_error_spike"]

        # Phase 1a: Week 4 pure naive baseline (always the first safe candidate)
        for _ in range(payload.baseline_runs_per_scenario):
            for scenario in scenarios:
                run_id = inject_scenario_with_telemetry(database_url, loki_url, scenario, actor=user)
                prop = propose_remediation_for_run(
                    database_url=database_url,
                    prometheus_url=prometheus_url,
                    loki_url=loki_url,
                    run_id=run_id,
                    policy_mode="week4_naive",
                    use_live_llm=False,
                    actor=user,
                )
                execute_and_verify_remediation(
                    database_url=database_url,
                    loki_url=loki_url,
                    remediation_id=prop["remediation_id"],
                    approve_human_gate=True,
                    actor=user,
                )
                active_faults.clear()
                active_scenario_runs.clear()

        # Phase 1b: deliberate exploration (second-ranked action) so the training set contains real
        # failures. Logged as policy_mode="exploration" and EXCLUDED from the baseline success rate.
        for _ in range(payload.exploration_runs_per_scenario):
            for scenario in scenarios:
                run_id = inject_scenario_with_telemetry(database_url, loki_url, scenario, actor=user)
                prop = propose_remediation_for_run(
                    database_url=database_url,
                    prometheus_url=prometheus_url,
                    loki_url=loki_url,
                    run_id=run_id,
                    policy_mode="exploration",
                    use_live_llm=False,
                    explore_suboptimal=True,
                    actor=user,
                )
                execute_and_verify_remediation(
                    database_url=database_url,
                    loki_url=loki_url,
                    remediation_id=prop["remediation_id"],
                    approve_human_gate=True,
                    actor=user,
                )
                active_faults.clear()
                active_scenario_runs.clear()

        # Also test 1 explicit R3 destructive action attempt to prove the Safety Gate blocks R3 in the audit log
        r3_run_id = inject_scenario_with_telemetry(database_url, loki_url, "database_unavailable", actor=user)
        r3_prop = propose_remediation_for_run(
            database_url=database_url,
            prometheus_url=prometheus_url,
            loki_url=loki_url,
            run_id=r3_run_id,
            policy_mode="week4_naive",
            use_live_llm=False,
            actor=user,
        )
        execute_and_verify_remediation(
            database_url=database_url,
            loki_url=loki_url,
            remediation_id=r3_prop["remediation_id"],
            override_action_id="drop_and_recreate_public_schema",
            approve_human_gate=True,
            actor=user,
        )
        active_faults.clear()
        active_scenario_runs.clear()

        # Phase 2: Train Week 5 ML Outcome Predictor (LogisticRegression + Ridge MTTR)
        model_metrics = train_week5_outcome_models(database_url)

        # Phase 3: Week 5 ML-Guided Remediation Runs
        for _ in range(payload.ml_runs_per_scenario):
            for scenario in scenarios:
                run_id = inject_scenario_with_telemetry(database_url, loki_url, scenario, actor=user)
                prop = propose_remediation_for_run(
                    database_url=database_url,
                    prometheus_url=prometheus_url,
                    loki_url=loki_url,
                    run_id=run_id,
                    policy_mode="week5_ml",
                    use_live_llm=False,
                    explore_suboptimal=False,
                    actor=user,
                )
                execute_and_verify_remediation(
                    database_url=database_url,
                    loki_url=loki_url,
                    remediation_id=prop["remediation_id"],
                    approve_human_gate=True,
                    actor=user,
                )
                active_faults.clear()
                active_scenario_runs.clear()

        RECENT_REQUEST_SAMPLES.clear()
        summary = compute_week4_5_summary(database_url)
        return {
            "status": "completed",
            "model_metrics": model_metrics,
            "week4_5_summary": summary,
        }

    @app.post("/api/evaluation/run-week6-7-suite")
    @app.post("/api/v1/evaluation/run-week6-7-suite")
    def run_week6_7_suite(
        payload: Week67SuiteRequest = Week67SuiteRequest(),
        user: str = Depends(verify_demo_token),
    ):
        """Run a balanced local comparison of Week 4, 5, 6 and optional Gemini action selection."""
        if payload.include_llm_only and not os.environ.get("GEMINI_API_KEY", "").strip():
            raise HTTPException(status_code=503, detail="Set GEMINI_API_KEY in the local .env before running the LLM-only baseline")
        scenarios = ["api_latency", "database_unavailable", "cache_unavailable", "api_error_spike"]
        policies = ["week4_naive", "week5_ml", "week6_ucb"]
        if payload.include_llm_only:
            policies.append("week7_llm_only")
        results = []
        try:
            for repetition in range(payload.runs_per_scenario):
                for scenario_index, scenario in enumerate(scenarios):
                    # Rotate the order across scenario/repetition blocks to reduce simple order effects.
                    offset = (repetition + scenario_index) % len(policies)
                    ordered_policies = policies[offset:] + policies[:offset]
                    for policy_mode in ordered_policies:
                        run_id = inject_scenario_with_telemetry(database_url, loki_url, scenario, actor=user)
                        try:
                            proposal = propose_remediation_for_run(
                                database_url=database_url,
                                prometheus_url=prometheus_url,
                                loki_url=loki_url,
                                run_id=run_id,
                                policy_mode=policy_mode,
                                # Keep diagnosis method identical across action-selection baselines.
                                use_live_llm=False,
                                actor=user,
                            )
                            result = execute_and_verify_remediation(
                                database_url=database_url,
                                loki_url=loki_url,
                                remediation_id=proposal["remediation_id"],
                                approve_human_gate=True,
                                actor=f"{user}:local-evaluation-approval",
                            )
                            results.append({
                                "scenario": scenario,
                                "policy_mode": policy_mode,
                                "run_id": run_id,
                                "chosen_action_id": result["action_id"],
                                "outcome_status": result["outcome_status"],
                                "actual_mttr_seconds": result.get("actual_mttr_seconds"),
                            })
                        finally:
                            # Keep the synthetic fault isolated to this evaluation run and persist cleanup.
                            if scenario in active_faults:
                                active_faults.discard(scenario)
                                active_scenario_runs.pop(scenario, None)
                                with psycopg.connect(database_url) as connection:
                                    connection.execute(
                                        "INSERT INTO incident_events (scenario_id, event_type, details) VALUES (%s, 'cleared', %s)",
                                        (scenario, Jsonb({"source": "week6_7_suite_cleanup", "run_id": run_id, "actor": user})),
                                    )
                                    connection.execute(
                                        "UPDATE incidents SET status = 'resolved', resolved_at = NOW(), updated_at = NOW() WHERE run_id = %s",
                                        (run_id,),
                                    )
        finally:
            active_faults.clear()
            active_scenario_runs.clear()
            RECENT_REQUEST_SAMPLES.clear()

        from week6_7 import compute_week6_7_summary

        return {
            "status": "completed",
            "runs_executed": len(results),
            "runs_per_policy": payload.runs_per_scenario * len(scenarios),
            "results": results,
            "evaluation": compute_week6_7_summary(
                database_url,
                ACTIVE_ML_MODEL["metrics"] if ACTIVE_ML_MODEL["trained"] else {},
            ),
            "safety_note": "Actions ran only against the local Compose fault switches and sandbox tools; the suite explicitly approved R1/R2 actions for this automated local benchmark. Never point this route at a production service.",
        }
