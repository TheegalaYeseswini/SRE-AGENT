"""Week 2 observability, controlled fault injection, and persistence routes."""

import json
import math
import time
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import urlencode
from urllib.request import urlopen

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg.types.json import Jsonb

active_faults: set[str] = set()
SUPPORTED_FAULTS = {
    "api_latency",
    "database_unavailable",
    "cache_unavailable",
    "api_error_spike",
}

REQUESTS = Counter(
    "sre_http_requests_total",
    "HTTP requests received by the sample API",
    ["method", "route", "status_code"],
)
REQUEST_DURATION = Histogram(
    "sre_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)


class IncidentCreate(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=2000)


class IncidentUpdate(BaseModel):
    status: Literal["open", "acknowledged", "resolved"]


class ExperienceWrite(BaseModel):
    record: dict[str, Any]


def initialize_week2_tables(database_url: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS incidents (
                id BIGSERIAL PRIMARY KEY,
                scenario_id TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'acknowledged', 'resolved')),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS incident_events (
                id BIGSERIAL PRIMARY KEY,
                scenario_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK (event_type IN ('injected', 'cleared')),
                details JSONB NOT NULL DEFAULT '{}'::jsonb,
                occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS experience_records (
                id BIGSERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,
                scenario_id TEXT NOT NULL,
                record JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        # Fault switches live in memory. If the API was restarted while a
        # switch was on, close its last persisted injection event in history.
        for scenario in SUPPORTED_FAULTS:
            last_event = connection.execute(
                "SELECT event_type FROM incident_events "
                "WHERE scenario_id = %s ORDER BY id DESC LIMIT 1",
                (scenario,),
            ).fetchone()
            if last_event and last_event[0] == "injected":
                connection.execute(
                    "INSERT INTO incident_events (scenario_id, event_type, details) "
                    "VALUES (%s, 'cleared', %s)",
                    (scenario, Jsonb({"source": "api_restart"})),
                )


def install_week2(
    app: FastAPI, database_url: str, demo_token: str, prometheus_url: str
) -> None:
    def verify_demo_token(x_demo_token: str = Header(default="")) -> str:
        if x_demo_token != demo_token:
            raise HTTPException(status_code=401, detail="Missing or invalid demo token")
        return "local-demo-user"

    @app.middleware("http")
    async def collect_request_metrics(request, call_next):
        started = time.perf_counter()
        status_code = "500"
        response = None
        try:
            response = await call_next(request)
            if (
                request.url.path == "/api/summary"
                and "api_error_spike" in active_faults
            ):
                response = JSONResponse(
                    status_code=500,
                    content={"detail": "Injected API error spike"},
                )
            status_code = str(response.status_code)
            return response
        finally:
            route_object = request.scope.get("route")
            route = getattr(route_object, "path", request.url.path)
            if route not in {"/metrics", "/health", "/api/telemetry"}:
                REQUESTS.labels(request.method, route, status_code).inc()
                REQUEST_DURATION.labels(request.method, route).observe(
                    time.perf_counter() - started
                )

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    def query_prometheus(query: str) -> float | None:
        url = f"{prometheus_url.rstrip('/')}/api/v1/query?{urlencode({'query': query})}"
        try:
            with urlopen(url, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
            results = payload.get("data", {}).get("result", [])
            if not results:
                return None
            value = float(results[0]["value"][1])
            return value if math.isfinite(value) else None
        except Exception as error:
            raise HTTPException(
                status_code=503, detail="Prometheus has no available response"
            ) from error

    def load_telemetry() -> dict[str, Any]:
        return {
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "api_up": query_prometheus('up{job="sre-agent-api"}'),
            "request_rate_per_second": query_prometheus(
                'sum(rate(sre_http_requests_total{route!~"/metrics|/health|/api/telemetry"}[1m]))'
            ),
            "p95_latency_seconds": query_prometheus(
                'histogram_quantile(0.95, sum(rate(sre_http_request_duration_seconds_bucket{route="/api/summary"}[1m])) by (le))'
            ),
            "http_5xx_per_second": query_prometheus(
                'sum(rate(sre_http_requests_total{status_code=~"5..",route!~"/metrics|/health|/api/telemetry"}[1m]))'
            ),
        }

    @app.get("/api/telemetry")
    def telemetry(_user: str = Depends(verify_demo_token)):
        return load_telemetry()

    @app.get("/api/diagnosis/evidence")
    def diagnosis_evidence(_user: str = Depends(verify_demo_token)):
        telemetry = load_telemetry()
        metric_names = {
            "api_up": "prom_api_up",
            "request_rate_per_second": "prom_request_rate",
            "p95_latency_seconds": "prom_api_p95_latency_seconds",
            "http_5xx_per_second": "prom_api_5xx_per_second",
        }
        return {
            "observed_at": telemetry["observed_at"],
            "signals": [
                {
                    "evidence_id": evidence_id,
                    "metric": metric_names[key],
                    "value": telemetry[key],
                }
                for key, evidence_id in [
                    ("api_up", "prom-api-up"),
                    ("request_rate_per_second", "prom-request-rate"),
                    ("p95_latency_seconds", "prom-api-p95-latency"),
                    ("http_5xx_per_second", "prom-api-5xx-rate"),
                ]
                if telemetry[key] is not None
            ],
        }

    @app.get("/_test/faults", include_in_schema=False)
    def list_faults(_user: str = Depends(verify_demo_token)):
        return {"active_faults": sorted(active_faults)}

    @app.put("/_test/faults/{scenario}")
    def inject_fault(scenario: str, _user: str = Depends(verify_demo_token)):
        if scenario not in SUPPORTED_FAULTS:
            raise HTTPException(status_code=404, detail="Unknown local test scenario")
        if scenario in active_faults:
            return {"scenario": scenario, "active": True, "already_active": True}
        active_faults.add(scenario)
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "INSERT INTO incident_events (scenario_id, event_type, details) "
                "VALUES (%s, 'injected', %s)",
                (scenario, Jsonb({"source": "local_fault_injection"})),
            )
        return {"scenario": scenario, "active": True}

    @app.delete("/_test/faults/{scenario}")
    def clear_fault(scenario: str, _user: str = Depends(verify_demo_token)):
        if scenario not in SUPPORTED_FAULTS:
            raise HTTPException(status_code=404, detail="Unknown local test scenario")
        if scenario not in active_faults:
            return {"scenario": scenario, "active": False, "was_active": False}
        active_faults.remove(scenario)
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "INSERT INTO incident_events (scenario_id, event_type, details) "
                "VALUES (%s, 'cleared', %s)",
                (scenario, Jsonb({"source": "local_fault_injection"})),
            )
        return {"scenario": scenario, "active": False}

    @app.get("/api/incidents")
    def list_incidents(_user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                "SELECT id, scenario_id, description, status, created_at, updated_at "
                "FROM incidents ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [incident_dict(row) for row in rows]

    @app.get("/api/incidents/events")
    def list_incident_events(_user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                "SELECT id, scenario_id, event_type, details, occurred_at "
                "FROM incident_events ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [
            {
                "id": row[0],
                "scenario_id": row[1],
                "event_type": row[2],
                "details": row[3],
                "occurred_at": row[4].isoformat(),
            }
            for row in rows
        ]

    @app.post("/api/incidents", status_code=201)
    def create_incident(payload: IncidentCreate, _user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "INSERT INTO incidents (scenario_id, description) VALUES (%s, %s) "
                "RETURNING id, scenario_id, description, status, created_at, updated_at",
                (payload.scenario_id, payload.description),
            ).fetchone()
        return incident_dict(row)

    @app.get("/api/incidents/{incident_id}")
    def get_incident(incident_id: int, _user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT id, scenario_id, description, status, created_at, updated_at "
                "FROM incidents WHERE id = %s",
                (incident_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        return incident_dict(row)

    @app.patch("/api/incidents/{incident_id}")
    def update_incident(
        incident_id: int,
        payload: IncidentUpdate,
        _user: str = Depends(verify_demo_token),
    ):
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "UPDATE incidents SET status = %s, updated_at = NOW() WHERE id = %s "
                "RETURNING id, scenario_id, description, status, created_at, updated_at",
                (payload.status, incident_id),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        return incident_dict(row)

    @app.delete("/api/incidents/{incident_id}", status_code=204)
    def delete_incident(incident_id: int, _user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            result = connection.execute("DELETE FROM incidents WHERE id = %s", (incident_id,))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Incident not found")
        return Response(status_code=204)

    @app.post("/api/experiences", status_code=201)
    def write_experience(payload: ExperienceWrite, _user: str = Depends(verify_demo_token)):
        record = payload.record
        required = {"run_id", "scenario_id", "features", "chosen_action", "outcome"}
        missing = required.difference(record)
        if missing:
            raise HTTPException(
                status_code=422,
                detail=f"Experience record is missing fields: {', '.join(sorted(missing))}",
            )
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "INSERT INTO experience_records (run_id, scenario_id, record) "
                "VALUES (%s, %s, %s) RETURNING id, created_at",
                (record["run_id"], record["scenario_id"], Jsonb(record)),
            ).fetchone()
        return {
            "id": row[0],
            "run_id": record["run_id"],
            "scenario_id": record["scenario_id"],
            "created_at": row[1].isoformat(),
        }

    @app.get("/api/experiences")
    def list_experiences(_user: str = Depends(verify_demo_token)):
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                "SELECT id, run_id, scenario_id, record, created_at "
                "FROM experience_records ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [
            {
                "id": row[0],
                "run_id": row[1],
                "scenario_id": row[2],
                "record": row[3],
                "created_at": row[4].isoformat(),
            }
            for row in rows
        ]


def incident_dict(row) -> dict[str, Any]:
    return {
        "id": row[0],
        "scenario_id": row[1],
        "description": row[2],
        "status": row[3],
        "created_at": row[4].isoformat(),
        "updated_at": row[5].isoformat(),
    }
