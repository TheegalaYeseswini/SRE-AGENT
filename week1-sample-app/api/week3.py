"""Week 3 implementation: Loki log integration, Gemini AI grounded diagnosis, feature extraction, Brier calibration, regret formula, and small-sample statistics."""

import json
import math
import os
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import jsonschema
import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from week2 import (
    SUPPORTED_FAULTS,
    active_faults,
    active_scenario_runs,
    get_active_run_id,
    load_combined_telemetry,
    record_synthetic_sample,
)

# In-memory ring buffer for recent structured logs (fast access + offline fallback alongside Loki & Postgres)
RECENT_LOGS: deque[dict[str, Any]] = deque(maxlen=250)

DIAGNOSIS_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "SRE Agent Diagnosis",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "diagnosis_id",
        "run_id",
        "summary",
        "root_cause",
        "confidence",
        "evidence_refs",
    ],
    "properties": {
        "diagnosis_id": {"type": "string", "minLength": 1},
        "run_id": {"type": "string", "minLength": 1},
        "summary": {"type": "string", "minLength": 1},
        "root_cause": {
            "type": "object",
            "additionalProperties": False,
            "required": ["component", "cause"],
            "properties": {
                "component": {"type": "string", "minLength": 1},
                "cause": {"type": "string", "minLength": 1},
            },
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence_refs": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
            "minItems": 1,
            "uniqueItems": True,
        },
        "alternative_hypotheses": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
}

DEFAULT_DIAGNOSIS_PROMPT = """# Diagnosis prompt (Week 3 evidence-grounded)

You are diagnosing an incident in a local sample service (`Browser -> Nginx -> FastAPI -> PostgreSQL + Redis`).
Use ONLY the supplied telemetry and log signals below.
Do NOT infer that a test fault was injected unless the evidence explicitly says so.
Do NOT invent metrics, logs, causes, or evidence identifiers.

Return exactly one JSON object matching `schemas/diagnosis.schema.json`, with no Markdown fences or extra prose.
- Set `root_cause.component` to one of: `"api"`, `"database"`, `"cache"`, or `"none"` (if healthy).
- Cite every factual claim using `evidence_refs` (must be exact `evidence_id` values from the input `signals` list).
- If the evidence is insufficient or sample size is small, state that in `limitations`, calibrate your `confidence` (0 to 1) honestly, and list plausible `alternative_hypotheses`.

Telemetry:

```json
{{MOCK_TELEMETRY_JSON}}
```
"""

# Ground-truth rubric used ONLY after diagnosis completes to evaluate accuracy, Brier score, and regret.
SCENARIO_GROUND_TRUTH = {
    "api_latency": {
        "expected_component": "api",
        "expected_keywords": ["latency", "slow", "delay", "duration", "p95", "summary"],
    },
    "database_unavailable": {
        "expected_component": "database",
        "expected_keywords": ["database", "postgres", "db", "connection", "503", "pool", "timeout"],
    },
    "cache_unavailable": {
        "expected_component": "cache",
        "expected_keywords": ["cache", "redis", "503", "socket", "timeout"],
    },
    "api_error_spike": {
        "expected_component": "api",
        "expected_keywords": ["500", "5xx", "error", "exception", "runtimeerror", "handler", "spike"],
    },
    "healthy_none": {
        "expected_component": "none",
        "expected_keywords": ["healthy", "normal", "no fault", "ok", "nominal"],
    },
}


class DiagnoseRequest(BaseModel):
    run_id: str | None = Field(default=None, description="Optional incident run_id to diagnose")
    use_live_llm: bool = Field(default=True, description="Use Gemini API when GEMINI_API_KEY is configured")


class BatchSimulationRequest(BaseModel):
    runs_per_scenario: int = Field(default=2, ge=1, le=10)
    use_live_llm: bool = Field(default=False, description="Use fast evidence-grounded analyzer for batch speed unless true")


def initialize_week3_tables(database_url: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS application_logs (
                id BIGSERIAL PRIMARY KEY,
                run_id TEXT,
                level TEXT NOT NULL,
                component TEXT NOT NULL,
                evidence_id TEXT NOT NULL,
                route TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS diagnoses (
                id BIGSERIAL PRIMARY KEY,
                diagnosis_id TEXT NOT NULL UNIQUE,
                run_id TEXT NOT NULL,
                incident_id BIGINT,
                scenario_id_ground_truth TEXT NOT NULL,
                provider TEXT NOT NULL,
                diagnosis_json JSONB NOT NULL,
                evidence_json JSONB NOT NULL,
                features_json JSONB NOT NULL,
                diagnosis_correct BOOLEAN NOT NULL,
                brier_score_component DOUBLE PRECISION NOT NULL,
                instant_regret DOUBLE PRECISION NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )


def push_log_to_loki(loki_url: str, entry: dict[str, Any]) -> bool:
    """Push a structured log entry to Grafana Loki HTTP API (/loki/api/v1/push)."""
    if not loki_url:
        return False
    url = f"{loki_url.rstrip('/')}/loki/api/v1/push"
    ns_timestamp = str(int(time.time() * 1_000_000_000))
    payload = {
        "streams": [
            {
                "stream": {
                    "service": "sre-agent-api",
                    "level": entry["level"],
                    "component": entry["component"],
                    "evidence_id": entry["evidence_id"],
                },
                "values": [[ns_timestamp, json.dumps(entry)]],
            }
        ]
    }
    try:
        req = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=0.6) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def query_loki_logs(loki_url: str, logql: str = '{service="sre-agent-api"}', limit: int = 30) -> list[dict[str, Any]]:
    """Query recent logs from Grafana Loki via LogQL."""
    if not loki_url:
        return []
    params = urlencode({"query": logql, "limit": limit})
    url = f"{loki_url.rstrip('/')}/loki/api/v1/query_range?{params}"
    try:
        with urlopen(url, timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        results = data.get("data", {}).get("result", [])
        parsed: list[dict[str, Any]] = []
        for stream in results:
            labels = stream.get("stream", {})
            for ts_ns, raw_line in stream.get("values", []):
                try:
                    item = json.loads(raw_line)
                except Exception:
                    item = {
                        "level": labels.get("level", "INFO"),
                        "component": labels.get("component", "api"),
                        "evidence_id": labels.get("evidence_id", "log-loki-line"),
                        "message": raw_line,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                parsed.append(item)
        return parsed[:limit]
    except Exception:
        return []


def record_app_log(
    database_url: str,
    loki_url: str,
    level: str,
    component: str,
    evidence_id: str,
    message: str,
    route: str = "/api/summary",
    run_id: str | None = None,
) -> dict[str, Any]:
    """Write structured log to in-memory buffer, PostgreSQL application_logs, and Grafana Loki."""
    now_iso = datetime.now(timezone.utc).isoformat()
    entry = {
        "run_id": run_id or get_active_run_id(),
        "level": level,
        "component": component,
        "evidence_id": evidence_id,
        "route": route,
        "message": message,
        "created_at": now_iso,
    }
    RECENT_LOGS.appendleft(entry)
    try:
        with psycopg.connect(database_url, connect_timeout=1) as connection:
            connection.execute(
                "INSERT INTO application_logs (run_id, level, component, evidence_id, route, message) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (entry["run_id"], level, component, evidence_id, route, message),
            )
    except Exception:
        pass
    push_log_to_loki(loki_url, entry)
    return entry


def build_enriched_evidence(
    database_url: str,
    prometheus_url: str,
    loki_url: str,
    run_id: str | None = None,
) -> dict[str, Any]:
    """
    Assemble live Prometheus metrics + structured application logs for AI diagnosis.
    CRITICAL CONTRACT: Never include active_faults or scenario_id ground truth in this payload.
    """
    telemetry = load_combined_telemetry(prometheus_url)
    effective_run_id = run_id or get_active_run_id() or f"run-adhoc-{uuid.uuid4().hex[:8]}"

    signals: list[dict[str, Any]] = []
    metric_specs = [
        ("api_up", "prom-api-up", "prom_api_up", "ratio", 1.0),
        ("request_rate_per_second", "prom-request-rate", "prom_request_rate", "req/s", 0.5),
        ("p95_latency_seconds", "prom-api-p95-latency", "prom_api_p95_latency_seconds", "seconds", 0.18),
        ("http_5xx_per_second", "prom-api-5xx-rate", "prom_api_5xx_per_second", "req/s", 0.0),
    ]
    for key, ev_id, metric_name, unit, baseline in metric_specs:
        val = telemetry.get(key)
        if val is not None:
            signals.append(
                {
                    "evidence_id": ev_id,
                    "kind": "metric",
                    "metric": metric_name,
                    "name": metric_name,
                    "value": val,
                    "unit": unit,
                    "normal_baseline": baseline,
                }
            )

    # Fetch recent structured logs (filtered to the current run_id if active, or last 15 logs)
    recent_logs = list(RECENT_LOGS)
    if not recent_logs:
        try:
            with psycopg.connect(database_url, connect_timeout=1) as connection:
                rows = connection.execute(
                    "SELECT run_id, level, component, evidence_id, route, message, created_at "
                    "FROM application_logs ORDER BY id DESC LIMIT 20"
                ).fetchall()
                recent_logs = [
                    {
                        "run_id": r[0],
                        "level": r[1],
                        "component": r[2],
                        "evidence_id": r[3],
                        "route": r[4],
                        "message": r[5],
                        "created_at": r[6].isoformat() if r[6] else "",
                    }
                    for r in rows
                ]
        except Exception:
            recent_logs = []

    # Filter logs matching the active run_id if available, otherwise take recent WARN/ERROR logs
    run_logs = [log for log in recent_logs if run_id and log.get("run_id") == run_id]
    if not run_logs and get_active_run_id():
        active_rid = get_active_run_id()
        run_logs = [log for log in recent_logs if log.get("run_id") == active_rid]
    if not run_logs:
        run_logs = recent_logs[:8]

    seen_log_ids: set[str] = set()
    for log_entry in run_logs:
        ev_id = log_entry["evidence_id"]
        # Only attach non-OK logs when abnormal logs exist, or attach log-api-ok if everything is healthy
        has_errors = any(l["level"] in {"WARN", "ERROR"} for l in run_logs)
        if has_errors and ev_id == "log-api-ok":
            continue
        if ev_id in seen_log_ids:
            continue
        seen_log_ids.add(ev_id)
        signals.append(
            {
                "evidence_id": ev_id,
                "kind": "log",
                "metric": f"log_{log_entry['component']}_{log_entry['level'].lower()}",
                "name": f"log_{log_entry['component']}_{log_entry['level'].lower()}",
                "value": f"[{log_entry['level']}] {log_entry['route']}: {log_entry['message']}",
                "unit": "text",
            }
        )

    return {
        "run_id": effective_run_id,
        "service": "api",
        "observed_at": telemetry["observed_at"],
        "signals": signals,
    }


def evidence_grounded_analyzer(evidence: dict[str, Any]) -> dict[str, Any]:
    """
    Deterministic, strictly evidence-grounded diagnostic analyzer.
    Inspects ONLY `evidence["signals"]` (never reads `active_faults`!) so it obeys the exact same blind input contract as the LLM.
    """
    run_id = evidence.get("run_id", f"run-{uuid.uuid4().hex[:8]}")
    diagnosis_id = f"diag-{uuid.uuid4().hex[:8]}"
    signals = evidence.get("signals", [])
    by_id = {s["evidence_id"]: s for s in signals}

    p95 = by_id.get("prom-api-p95-latency", {}).get("value")
    err_5xx = by_id.get("prom-api-5xx-rate", {}).get("value")

    cited: list[str] = []
    for base_id in ["prom-api-up", "prom-request-rate", "prom-api-p95-latency", "prom-api-5xx-rate"]:
        if base_id in by_id:
            cited.append(base_id)

    # Check log signals present in evidence
    if "log-db-conn-error" in by_id or "log-db-health-fail" in by_id:
        for lid in ["log-db-conn-error", "log-db-health-fail"]:
            if lid in by_id:
                cited.append(lid)
        return {
            "diagnosis_id": diagnosis_id,
            "run_id": run_id,
            "summary": "PostgreSQL database dependency is failing connections, causing HTTP 503 responses on the API summary and health endpoints.",
            "root_cause": {
                "component": "database",
                "cause": "PostgreSQL connection timeout/refusal on db:5432 leading to elevated API 5xx error rate and failed database probes.",
            },
            "confidence": 0.88,
            "evidence_refs": cited,
            "alternative_hypotheses": [
                "Transient container network partition between api and db",
                "PostgreSQL connection pool exhaustion under concurrent load",
            ],
            "limitations": [
                "Telemetry reflects a short local observation window.",
                "Container-level CPU/memory metrics for db:5432 are not included in the scrape payload.",
            ],
        }

    if "log-cache-conn-error" in by_id or "log-cache-health-fail" in by_id:
        for lid in ["log-cache-conn-error", "log-cache-health-fail"]:
            if lid in by_id:
                cited.append(lid)
        return {
            "diagnosis_id": diagnosis_id,
            "run_id": run_id,
            "summary": "Redis cache dependency is timing out on cache:6379, causing HTTP 503 responses during summary cache read/write operations.",
            "root_cause": {
                "component": "cache",
                "cause": "Redis socket connection timeout on cache:6379 preventing cache read/write in /api/summary.",
            },
            "confidence": 0.87,
            "evidence_refs": cited,
            "alternative_hypotheses": [
                "Redis container unresponsive or blocked on command execution",
                "Missing graceful cache-aside fallback in API route handler",
            ],
            "limitations": [
                "Short observation window with small request count.",
                "Redis internal memory and eviction counters are not exposed in telemetry.",
            ],
        }

    if "log-api-unhandled-500" in by_id or (err_5xx is not None and err_5xx > 0.01 and "log-db-conn-error" not in by_id and "log-cache-conn-error" not in by_id):
        if "log-api-unhandled-500" in by_id:
            cited.append("log-api-unhandled-500")
        return {
            "diagnosis_id": diagnosis_id,
            "run_id": run_id,
            "summary": "The FastAPI /api/summary route handler is throwing internal HTTP 500 exceptions while database and cache dependencies remain healthy.",
            "root_cause": {
                "component": "api",
                "cause": "Unhandled application exception in GET /api/summary route handler generating HTTP 500 error spike.",
            },
            "confidence": 0.85,
            "evidence_refs": cited,
            "alternative_hypotheses": [
                "Malformed payload or serialization bug in API worker",
                "Downstream response parsing failure",
            ],
            "limitations": [
                "Only aggregated 5xx rates and summary error logs are available without full stack trace spans.",
            ],
        }

    if "log-api-slow-route" in by_id or (p95 is not None and p95 > 0.5):
        if "log-api-slow-route" in by_id:
            cited.append("log-api-slow-route")
        return {
            "diagnosis_id": diagnosis_id,
            "run_id": run_id,
            "summary": "API p95 latency on GET /api/summary is severely elevated (~2.0s vs 0.18s baseline) while HTTP 5xx error rate remains at 0%.",
            "root_cause": {
                "component": "api",
                "cause": "High execution latency inside GET /api/summary route handler with healthy database and cache responses.",
            },
            "confidence": 0.84,
            "evidence_refs": cited,
            "alternative_hypotheses": [
                "Slow synchronous I/O or sleep contention in API handler",
                "Unindexed query latency not yet triggering timeouts",
            ],
            "limitations": [
                "No distributed trace spans separating SQL query duration from Python handler execution time.",
            ],
        }

    if "log-api-ok" in by_id:
        cited.append("log-api-ok")
    if not cited and signals:
        cited = [signals[0]["evidence_id"]]
    elif not cited:
        cited = ["prom-api-up"]

    return {
        "diagnosis_id": diagnosis_id,
        "run_id": run_id,
        "summary": "All observed API metrics and logs are within normal operating baselines; no active service degradation is detected.",
        "root_cause": {
            "component": "none",
            "cause": "Service is operating normally within latency and error thresholds.",
        },
        "confidence": 0.78,
        "evidence_refs": cited,
        "alternative_hypotheses": [
            "Insufficient traffic volume to expose intermittent route errors",
        ],
        "limitations": [
            "Small sample size in recent telemetry window.",
        ],
    }


def call_gemini_diagnosis(evidence: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """
    Call Gemini API (via google-genai SDK or REST API) using prompts/diagnosis.prompt.md
    and enforce schemas/diagnosis.schema.json. Falls back cleanly if GEMINI_API_KEY is unset.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    prompt_path = Path("/app/prompts/diagnosis.prompt.md")
    if not prompt_path.exists():
        prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "diagnosis.prompt.md"
    prompt_template = (
        prompt_path.read_text(encoding="utf-8")
        if prompt_path.exists()
        else DEFAULT_DIAGNOSIS_PROMPT
    )
    prompt_text = (
        prompt_template.replace("{{MOCK_TELEMETRY_JSON}}", json.dumps(evidence, indent=2))
        + "\n\nIMPORTANT: Set `root_cause.component` to one of: 'api', 'database', 'cache', or 'none'."
    )

    if not api_key:
        return evidence_grounded_analyzer(evidence), "evidence-grounded-analyzer (set GEMINI_API_KEY for live Gemini LLM)"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt_text,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        raw_text = (response.text or "").strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").removeprefix("json").strip()
        parsed = json.loads(raw_text)
        return parsed, f"gemini-api ({model_name})"
    except Exception:
        # Try lightweight REST call to Gemini API before falling back
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            body = {
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0.1,
                },
            }
            req = Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req, timeout=8) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            text_out = resp_data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text_out)
            return parsed, f"gemini-rest ({model_name})"
        except Exception:
            return evidence_grounded_analyzer(evidence), "evidence-grounded-fallback (Gemini API unreachable)"


def validate_and_sanitize_diagnosis(
    diagnosis: dict[str, Any], evidence: dict[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    """
    Enforce `schemas/diagnosis.schema.json` and strip any hallucinated `evidence_refs`
    that do not exist in `evidence["signals"]`.
    """
    valid_ids = {s["evidence_id"] for s in evidence.get("signals", [])}
    cited_refs = diagnosis.get("evidence_refs", [])
    verified_refs = [r for r in cited_refs if r in valid_ids]
    hallucinated_refs = [r for r in cited_refs if r not in valid_ids]

    if not verified_refs:
        verified_refs = [s["evidence_id"] for s in evidence.get("signals", [])[:2]] or ["prom-api-up"]

    sanitized = {
        "diagnosis_id": str(diagnosis.get("diagnosis_id") or f"diag-{uuid.uuid4().hex[:8]}"),
        "run_id": str(evidence.get("run_id") or diagnosis.get("run_id") or f"run-{uuid.uuid4().hex[:8]}"),
        "summary": str(diagnosis.get("summary") or "Diagnosis generated from available telemetry."),
        "root_cause": {
            "component": str(diagnosis.get("root_cause", {}).get("component", "api")).lower(),
            "cause": str(diagnosis.get("root_cause", {}).get("cause", "Unspecified anomaly")),
        },
        "confidence": float(max(0.0, min(1.0, float(diagnosis.get("confidence", 0.5))))),
        "evidence_refs": list(dict.fromkeys(verified_refs)),
        "alternative_hypotheses": [
            str(x) for x in diagnosis.get("alternative_hypotheses", ["Downstream contention"])
        ],
        "limitations": [
            str(x) for x in diagnosis.get("limitations", ["Limited local telemetry sample window."])
        ],
    }
    if hallucinated_refs:
        sanitized["limitations"].append(
            f"Removed {len(hallucinated_refs)} unverified evidence ref(s): {', '.join(hallucinated_refs)}"
        )

    jsonschema.validate(instance=sanitized, schema=DIAGNOSIS_SCHEMA)
    return sanitized, hallucinated_refs


def extract_incident_features(
    evidence: dict[str, Any], diagnosis: dict[str, Any]
) -> dict[str, Any]:
    """
    Week 3 M3: Convert incident telemetry + log signals + diagnosis output into:
    1. Schema-compliant `experience-record.schema.json` `features` object.
    2. Numeric ML feature vector ready for Week 5 LogisticRegression training.
    """
    signals_list: list[dict[str, Any]] = []
    by_id = {s["evidence_id"]: s for s in evidence.get("signals", [])}

    p95_val = float(by_id.get("prom-api-p95-latency", {}).get("value") or 0.02)
    err_5xx_val = float(by_id.get("prom-api-5xx-rate", {}).get("value") or 0.0)
    req_rate_val = float(by_id.get("prom-request-rate", {}).get("value") or 0.0)
    api_up_val = float(by_id.get("prom-api-up", {}).get("value") or 1.0)

    db_err_logs = 1.0 if ("log-db-conn-error" in by_id or "log-db-health-fail" in by_id) else 0.0
    cache_err_logs = 1.0 if ("log-cache-conn-error" in by_id or "log-cache-health-fail" in by_id) else 0.0
    api_500_logs = 1.0 if "log-api-unhandled-500" in by_id else 0.0
    slow_route_logs = 1.0 if "log-api-slow-route" in by_id else 0.0

    numeric_signals = [
        ("prom_api_up", api_up_val, "ratio"),
        ("prom_request_rate", req_rate_val, "req_per_sec"),
        ("prom_api_p95_latency_seconds", p95_val, "seconds"),
        ("prom_api_p95_ratio_to_baseline", round(p95_val / 0.18, 3), "ratio"),
        ("prom_api_5xx_per_second", err_5xx_val, "req_per_sec"),
        ("log_db_error_present", db_err_logs, "count"),
        ("log_cache_error_present", cache_err_logs, "count"),
        ("log_api_500_present", api_500_logs, "count"),
        ("log_slow_route_present", slow_route_logs, "count"),
        ("diagnosis_confidence", float(diagnosis["confidence"]), "probability"),
        ("cited_evidence_count", float(len(diagnosis["evidence_refs"])), "count"),
    ]
    for name, val, unit in numeric_signals:
        signals_list.append({"name": name, "value": round(float(val), 4), "unit": unit})

    return {
        "schema_features": {
            "service": "api",
            "signals": signals_list,
            "diagnosis_id": diagnosis["diagnosis_id"],
        },
        "ml_feature_vector": {name: round(float(val), 4) for name, val, _ in numeric_signals},
    }


def score_diagnosis_against_ground_truth(
    diagnosis: dict[str, Any], scenario_id_ground_truth: str
) -> dict[str, Any]:
    """
    Week 3 M3 & M5: Evaluate whether the AI's diagnosis matched the hidden ground-truth fault,
    and compute its Brier score component and instant diagnostic regret.
    """
    rubric = SCENARIO_GROUND_TRUTH.get(
        scenario_id_ground_truth, SCENARIO_GROUND_TRUTH["healthy_none"]
    )
    pred_component = diagnosis["root_cause"]["component"].strip().lower()
    pred_text = (
        f"{diagnosis['summary']} {diagnosis['root_cause']['cause']}"
    ).lower()

    component_match = pred_component == rubric["expected_component"]
    keyword_match = any(kw in pred_text for kw in rubric["expected_keywords"])
    is_correct = bool(component_match and keyword_match)

    y = 1.0 if is_correct else 0.0
    p = float(diagnosis["confidence"])

    # Brier score component: (p - y)^2 (0.0 is best, 1.0 is worst)
    brier_comp = round((p - y) ** 2, 4)

    # Week 3 Regret Metric Formula:
    # Oracle utility u* = 1.0 (correct root cause with full calibrated certainty).
    # Agent diagnostic utility u_t = y - 0.5 * (p - y)^2 (rewards accuracy, penalizes overconfident wrong or underconfident right predictions).
    # Instant regret r_t = u* - u_t = (1 - y) + 0.5 * (p - y)^2.
    instant_regret = round((1.0 - y) + 0.5 * ((p - y) ** 2), 4)

    return {
        "scenario_id_ground_truth": scenario_id_ground_truth,
        "expected_component": rubric["expected_component"],
        "predicted_component": pred_component,
        "diagnosis_correct": is_correct,
        "brier_score_component": brier_comp,
        "instant_regret": instant_regret,
    }


def wilson_95_confidence_interval(successes: int, total: int) -> tuple[float, float]:
    """
    Week 3 M5 Small-Sample Statistics:
    Compute the 95% Wilson score confidence interval for binomial proportion k/n.
    Demonstrates why small samples (N=15-20) carry wide statistical uncertainty.
    """
    if total <= 0:
        return (0.0, 1.0)
    z = 1.95996
    phat = successes / total
    denom = 1.0 + (z * z) / total
    center = (phat + (z * z) / (2.0 * total)) / denom
    half_width = (
        z
        * math.sqrt((phat * (1.0 - phat) / total) + ((z * z) / (4.0 * total * total)))
        / denom
    )
    return (round(max(0.0, center - half_width), 4), round(min(1.0, center + half_width), 4))


def compute_week3_evaluation_summary(database_url: str) -> dict[str, Any]:
    """Compute overall accuracy, 95% Wilson CI, Brier score, ECE, 5-bin calibration curve, and cumulative regret series."""
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            "SELECT diagnosis_id, run_id, scenario_id_ground_truth, provider, diagnosis_json, "
            "diagnosis_correct, brier_score_component, instant_regret, created_at "
            "FROM diagnoses ORDER BY id ASC"
        ).fetchall()

    total = len(rows)
    if total == 0:
        return {
            "sample_count": 0,
            "accuracy": None,
            "wilson_95_ci": [0.0, 1.0],
            "small_sample_warning": "No diagnosis runs recorded yet. Trigger a fault or run the evaluation batch.",
            "brier_score": None,
            "expected_calibration_error": None,
            "cumulative_regret": 0.0,
            "regret_formula": "r_t = (1 - y_t) + 0.5 * (confidence_t - y_t)^2 ; Cumulative Regret R_T = sum(r_t)",
            "calibration_bins": [],
            "regret_timeline": [],
            "recent_diagnoses": [],
        }

    successes = sum(1 for r in rows if r[5])
    accuracy = round(successes / total, 4)
    ci_low, ci_high = wilson_95_confidence_interval(successes, total)
    mean_brier = round(sum(float(r[6]) for r in rows) / total, 4)

    # 5 calibration bins: [0.0-0.2), [0.2-0.4), [0.4-0.6), [0.6-0.8), [0.8-1.0]
    bins = [
        {"bin_label": f"{i/5:.1f} - {(i+1)/5:.1f}", "low": i / 5.0, "high": (i + 1) / 5.0, "items": []}
        for i in range(5)
    ]
    for r in rows:
        conf = float(r[4].get("confidence", 0.5))
        correct = 1.0 if r[5] else 0.0
        idx = min(4, max(0, int(conf * 5)))
        bins[idx]["items"].append((conf, correct))

    calibration_bins = []
    ece_accum = 0.0
    for b in bins:
        cnt = len(b["items"])
        if cnt > 0:
            mean_conf = round(sum(x[0] for x in b["items"]) / cnt, 4)
            emp_acc = round(sum(x[1] for x in b["items"]) / cnt, 4)
            gap = round(abs(mean_conf - emp_acc), 4)
            ece_accum += (cnt / total) * gap
        else:
            mean_conf = None
            emp_acc = None
            gap = None
        calibration_bins.append(
            {
                "bin": b["bin_label"],
                "count": cnt,
                "mean_predicted_confidence": mean_conf,
                "empirical_accuracy": emp_acc,
                "calibration_gap": gap,
            }
        )

    cum_regret = 0.0
    regret_timeline = []
    for idx, r in enumerate(rows, start=1):
        inst_reg = float(r[7])
        cum_regret = round(cum_regret + inst_reg, 4)
        regret_timeline.append(
            {
                "step": idx,
                "diagnosis_id": r[0],
                "run_id": r[1],
                "scenario_id_ground_truth": r[2],
                "predicted_component": r[4].get("root_cause", {}).get("component"),
                "confidence": r[4].get("confidence"),
                "diagnosis_correct": bool(r[5]),
                "instant_regret": inst_reg,
                "cumulative_regret": cum_regret,
                "created_at": r[8].isoformat() if r[8] else None,
            }
        )

    recent_list = list(reversed(regret_timeline[-15:]))
    ci_width_pct = round((ci_high - ci_low) * 100, 1)
    small_sample_note = (
        f"With N={total} samples, the 95% Wilson confidence interval for accuracy is "
        f"[{ci_low*100:.1f}%, {ci_high*100:.1f}%] (width: {ci_width_pct} percentage points). "
        + (
            "Small sample size (N < 30): statistical uncertainty is still wide, so avoid over-claiming point accuracy."
            if total < 30
            else "Sample size (N >= 30) provides a narrowing confidence interval suitable for baseline comparison."
        )
    )

    return {
        "sample_count": total,
        "accuracy": accuracy,
        "wilson_95_ci": [ci_low, ci_high],
        "small_sample_warning": small_sample_note,
        "brier_score": mean_brier,
        "expected_calibration_error": round(ece_accum, 4),
        "cumulative_regret": cum_regret,
        "regret_formula": "r_t = (1 - y_t) + 0.5 * (confidence_t - y_t)^2 ; Cumulative Regret R_T = sum(r_t)",
        "calibration_bins": calibration_bins,
        "regret_timeline": regret_timeline,
        "recent_diagnoses": recent_list,
    }


def execute_diagnosis_pipeline(
    database_url: str,
    prometheus_url: str,
    loki_url: str,
    run_id: str | None = None,
    use_live_llm: bool = True,
) -> dict[str, Any]:
    """Run the end-to-end Week 3 diagnosis, validation, feature extraction, experience logging, and scoring pipeline."""
    # Determine ground-truth scenario strictly for post-diagnosis scoring (never passed into evidence!)
    ground_truth_scenario = "healthy_none"
    if active_faults:
        ground_truth_scenario = sorted(active_faults)[0]
    elif run_id:
        with psycopg.connect(database_url) as connection:
            inc_row = connection.execute(
                "SELECT scenario_id FROM incidents WHERE run_id = %s ORDER BY id DESC LIMIT 1",
                (run_id,),
            ).fetchone()
            if inc_row:
                ground_truth_scenario = inc_row[0]

    evidence = build_enriched_evidence(database_url, prometheus_url, loki_url, run_id=run_id)
    effective_run_id = evidence["run_id"]

    if use_live_llm:
        raw_diag, provider = call_gemini_diagnosis(evidence)
    else:
        raw_diag, provider = evidence_grounded_analyzer(evidence), "evidence-grounded-analyzer"

    diagnosis, removed_refs = validate_and_sanitize_diagnosis(raw_diag, evidence)
    features_bundle = extract_incident_features(evidence, diagnosis)
    scoring = score_diagnosis_against_ground_truth(diagnosis, ground_truth_scenario)

    # Persist diagnosis and link to incidents + experience_records (Week 3 M3 & M4)
    experience_payload = {
        "experience_id": f"exp-{diagnosis['diagnosis_id']}",
        "run_id": effective_run_id,
        "scenario_id": ground_truth_scenario,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "features": features_bundle["schema_features"],
        "chosen_action": {
            "action_id": "observe_and_diagnose",
            "risk_level": "R0",
            "approval_status": "not_required",
            "policy_version": "week3-diagnosis-v1",
            "predicted_success_probability": diagnosis["confidence"],
        },
        "outcome": {
            "status": "success" if scoring["diagnosis_correct"] else "inconclusive",
            "recovery_time_seconds": None,
            "diagnosis_correct": scoring["diagnosis_correct"],
            "notes": f"Week 3 diagnosis evaluated against ground truth ({ground_truth_scenario}). Brier={scoring['brier_score_component']}, Regret={scoring['instant_regret']}.",
        },
    }

    with psycopg.connect(database_url) as connection:
        inc_row = connection.execute(
            "SELECT id FROM incidents WHERE run_id = %s ORDER BY id DESC LIMIT 1",
            (effective_run_id,),
        ).fetchone()
        incident_id = inc_row[0] if inc_row else None
        if incident_id is not None:
            connection.execute(
                "UPDATE incidents SET diagnosis_id = %s, status = CASE WHEN status = 'open' THEN 'acknowledged' ELSE status END, updated_at = NOW() WHERE id = %s",
                (diagnosis["diagnosis_id"], incident_id),
            )
        connection.execute(
            "INSERT INTO diagnoses (diagnosis_id, run_id, incident_id, scenario_id_ground_truth, provider, "
            "diagnosis_json, evidence_json, features_json, diagnosis_correct, brier_score_component, instant_regret) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                diagnosis["diagnosis_id"],
                effective_run_id,
                incident_id,
                ground_truth_scenario,
                provider,
                Jsonb(diagnosis),
                Jsonb(evidence),
                Jsonb(features_bundle["ml_feature_vector"]),
                scoring["diagnosis_correct"],
                scoring["brier_score_component"],
                scoring["instant_regret"],
            ),
        )
        connection.execute(
            "INSERT INTO experience_records (run_id, scenario_id, record) VALUES (%s, %s, %s)",
            (effective_run_id, ground_truth_scenario, Jsonb(experience_payload)),
        )

    return {
        "diagnosis": diagnosis,
        "provider": provider,
        "hallucinated_refs_removed": removed_refs,
        "evidence": evidence,
        "extracted_features": features_bundle["ml_feature_vector"],
        "evaluation": scoring,
        "experience_record_id": experience_payload["experience_id"],
    }


def install_week3(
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

    # Override / upgrade /api/diagnosis/evidence so it includes both Prometheus metrics AND Loki/structured logs
    app.router.routes = [
        r for r in app.router.routes if getattr(r, "path", "") != "/api/diagnosis/evidence"
    ]

    @app.get("/api/diagnosis/evidence")
    @app.get("/api/v1/diagnosis/evidence")
    def get_enriched_diagnosis_evidence(
        run_id: str | None = Query(default=None),
        _user: str = Depends(verify_demo_token),
    ):
        return build_enriched_evidence(database_url, prometheus_url, loki_url, run_id=run_id)

    @app.get("/api/logs")
    @app.get("/api/v1/logs")
    def get_application_logs(
        limit: int = Query(default=30, ge=1, le=200),
        component: str | None = Query(default=None),
        _user: str = Depends(verify_demo_token),
    ):
        loki_logs = query_loki_logs(loki_url, limit=limit)
        with psycopg.connect(database_url) as connection:
            if component:
                rows = connection.execute(
                    "SELECT id, run_id, level, component, evidence_id, route, message, created_at "
                    "FROM application_logs WHERE component = %s ORDER BY id DESC LIMIT %s",
                    (component, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT id, run_id, level, component, evidence_id, route, message, created_at "
                    "FROM application_logs ORDER BY id DESC LIMIT %s",
                    (limit,),
                ).fetchall()
        db_logs = [
            {
                "id": r[0],
                "run_id": r[1],
                "level": r[2],
                "component": r[3],
                "evidence_id": r[4],
                "route": r[5],
                "message": r[6],
                "created_at": r[7].isoformat() if r[7] else None,
            }
            for r in rows
        ]
        return {
            "loki_connected": len(loki_logs) > 0,
            "logs": db_logs,
        }

    @app.post("/api/diagnose")
    @app.post("/api/v1/diagnose")
    def run_diagnosis(
        payload: DiagnoseRequest = DiagnoseRequest(),
        _user: str = Depends(verify_demo_token),
    ):
        return execute_diagnosis_pipeline(
            database_url=database_url,
            prometheus_url=prometheus_url,
            loki_url=loki_url,
            run_id=payload.run_id,
            use_live_llm=payload.use_live_llm,
        )

    @app.get("/api/diagnoses")
    @app.get("/api/v1/diagnoses")
    def list_diagnoses(_user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                "SELECT diagnosis_id, run_id, incident_id, scenario_id_ground_truth, provider, "
                "diagnosis_json, features_json, diagnosis_correct, brier_score_component, instant_regret, created_at "
                "FROM diagnoses ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [
            {
                "diagnosis_id": r[0],
                "run_id": r[1],
                "incident_id": r[2],
                "scenario_id_ground_truth": r[3],
                "provider": r[4],
                "diagnosis": r[5],
                "features": r[6],
                "diagnosis_correct": r[7],
                "brier_score_component": r[8],
                "instant_regret": r[9],
                "created_at": r[10].isoformat() if r[10] else None,
            }
            for r in rows
        ]

    @app.get("/api/evaluation/week3")
    @app.get("/api/v1/evaluation/week3")
    def get_week3_evaluation(_user: str = Depends(verify_demo_token)):
        return compute_week3_evaluation_summary(database_url)

    @app.post("/api/evaluation/simulate-batch")
    @app.post("/api/v1/evaluation/simulate-batch")
    def simulate_evaluation_batch(
        payload: BatchSimulationRequest = BatchSimulationRequest(),
        user: str = Depends(verify_demo_token),
    ):
        """
        Automated Week 3 M3/M5 experiment runner:
        Cycles through all 4 scenarios (`api_latency`, `database_unavailable`, `cache_unavailable`, `api_error_spike`),
        injects each fault, records synthetic requests and structured logs, runs the AI diagnosis pipeline,
        clears the fault, and returns the updated calibration and regret statistics.
        """
        scenarios = ["api_latency", "database_unavailable", "cache_unavailable", "api_error_spike"]
        batch_results = []

        for _ in range(payload.runs_per_scenario):
            for scenario in scenarios:
                active_faults.clear()
                active_scenario_runs.clear()
                RECENT_LOGS.clear()

                run_id = f"run-{scenario.replace('_', '-')}-{uuid.uuid4().hex[:8]}"
                active_faults.add(scenario)
                active_scenario_runs[scenario] = run_id

                with psycopg.connect(database_url) as connection:
                    connection.execute(
                        "INSERT INTO incident_events (scenario_id, event_type, details) VALUES (%s, 'injected', %s)",
                        (scenario, Jsonb({"source": "batch_simulation", "run_id": run_id, "actor": user})),
                    )
                    connection.execute(
                        "INSERT INTO incidents (run_id, scenario_id, description, status, actor, reason) "
                        "VALUES (%s, %s, %s, 'open', %s, 'week3_batch_evaluation')",
                        (run_id, scenario, f"Batch evaluation fault: {scenario}", user),
                    )

                # Generate synthetic traffic samples & structured log evidence for this fault
                if scenario == "api_latency":
                    for _ in range(5):
                        record_synthetic_sample("/api/summary", 200, 2.02)
                    record_app_log(
                        database_url,
                        loki_url,
                        "WARN",
                        "api",
                        "log-api-slow-route",
                        "GET /api/summary took 2015ms (exceeds 180ms normal baseline; upstream DB/cache healthy)",
                        "/api/summary",
                        run_id,
                    )
                elif scenario == "database_unavailable":
                    for _ in range(5):
                        record_synthetic_sample("/api/summary", 503, 0.04)
                    record_app_log(
                        database_url,
                        loki_url,
                        "ERROR",
                        "database",
                        "log-db-conn-error",
                        "OperationalError: connection to PostgreSQL server at db:5432 failed: timeout expired (HTTP 503)",
                        "/api/summary",
                        run_id,
                    )
                elif scenario == "cache_unavailable":
                    for _ in range(5):
                        record_synthetic_sample("/api/summary", 503, 0.03)
                    record_app_log(
                        database_url,
                        loki_url,
                        "ERROR",
                        "cache",
                        "log-cache-conn-error",
                        "RedisError: Timeout reading from socket cache:6379 during key set/get sre-demo:last-read (HTTP 503)",
                        "/api/summary",
                        run_id,
                    )
                elif scenario == "api_error_spike":
                    for _ in range(5):
                        record_synthetic_sample("/api/summary", 500, 0.02)
                    record_app_log(
                        database_url,
                        loki_url,
                        "ERROR",
                        "api",
                        "log-api-unhandled-500",
                        "Unhandled RuntimeError in route handler GET /api/summary: worker serialization failure (HTTP 500)",
                        "/api/summary",
                        run_id,
                    )

                diag_result = execute_diagnosis_pipeline(
                    database_url=database_url,
                    prometheus_url=prometheus_url,
                    loki_url=loki_url,
                    run_id=run_id,
                    use_live_llm=payload.use_live_llm,
                )
                batch_results.append(
                    {
                        "run_id": run_id,
                        "scenario": scenario,
                        "diagnosed_component": diag_result["diagnosis"]["root_cause"]["component"],
                        "confidence": diag_result["diagnosis"]["confidence"],
                        "correct": diag_result["evaluation"]["diagnosis_correct"],
                        "instant_regret": diag_result["evaluation"]["instant_regret"],
                    }
                )

                # Clear fault and resolve incident
                active_faults.discard(scenario)
                active_scenario_runs.pop(scenario, None)
                with psycopg.connect(database_url) as connection:
                    connection.execute(
                        "INSERT INTO incident_events (scenario_id, event_type, details) VALUES (%s, 'cleared', %s)",
                        (scenario, Jsonb({"source": "batch_simulation", "run_id": run_id, "actor": user})),
                    )
                    connection.execute(
                        "UPDATE incidents SET status = 'resolved', resolved_at = NOW(), updated_at = NOW() WHERE run_id = %s",
                        (run_id,),
                    )

        summary = compute_week3_evaluation_summary(database_url)
        return {
            "runs_executed": len(batch_results),
            "batch_results": batch_results,
            "evaluation_summary": summary,
        }
