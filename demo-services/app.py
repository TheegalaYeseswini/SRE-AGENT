"""Small instrumented services used by the agent's closed fault catalogue."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Literal
from urllib.request import Request, urlopen

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, ConfigDict, Field

SERVICE = os.environ.get("SERVICE_NAME", "checkout-service")
API_TOKEN = os.environ.get("DEMO_API_TOKEN", "local-dev-token")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
LOKI_URL = os.environ.get("LOKI_URL", "http://loki:3100")
POOL_SIZE = max(1, int(os.environ.get("DB_POOL_SIZE", "4")))

REQUESTS = Counter("demo_service_requests_total", "Demo service requests", ["service", "route"])
SERVICE_UP = Gauge("demo_service_up", "Whether the demo service is serving", ["service"])
CPU_INJECTION_ACTIVE = Gauge("demo_cpu_injection_active", "CPU injection active", ["service"])
DB_POOL_WAITERS = Gauge("demo_db_pool_waiters", "Checkout service requests waiting on its pool")
OOM_INJECTIONS = Counter("demo_memory_injections_total", "Memory pressure injections", ["service"])
SERVICE_UP.labels(SERVICE).set(1)

_memory_holds: list[bytearray] = []
_memory_lock = threading.Lock()
_pool: ConnectionPool | None = None
_injection_lock = threading.Lock()
_active_injections: set[str] = set()


def structured_log(level: str, message: str, **fields: str | int | float) -> None:
    timestamp = time.time()
    record = {
        "timestamp": timestamp,
        "level": level,
        "service": SERVICE,
        "message": message,
        **fields,
    }
    encoded = json.dumps(record, separators=(",", ":"))
    print(encoded, flush=True)

    def push_to_loki() -> None:
        payload = json.dumps(
            {
                "streams": [
                    {
                        "stream": {"service": SERVICE, "level": level},
                        "values": [[str(int(timestamp * 1_000_000_000)), encoded]],
                    }
                ]
            }
        ).encode("utf-8")
        # The Compose configuration sets this internal destination to Loki's HTTP API.
        request = Request(
            f"{LOKI_URL.rstrip('/')}/loki/api/v1/push",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=0.5):  # nosec B310
                pass
        except (OSError, TimeoutError, ValueError) as error:
            print(
                json.dumps({"level": "WARN", "event": "loki_push_failed", "error": str(error)}),
                file=sys.stderr,
                flush=True,
            )

    threading.Thread(target=push_to_loki, daemon=True).start()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    global _pool
    if SERVICE == "checkout-service":
        if not DATABASE_URL:
            raise RuntimeError("checkout-service requires DATABASE_URL")
        _pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=POOL_SIZE, open=False)
        _pool.open(wait=False)
    yield
    if _pool is not None:
        _pool.close()


app = FastAPI(title=f"Demo {SERVICE}", lifespan=lifespan)


class InjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_seconds: int = Field(default=20, ge=1, le=60)
    memory_mb: int = Field(default=768, ge=16, le=1024)


@app.get("/health")
def health() -> dict[str, str]:
    REQUESTS.labels(SERVICE, "/health").inc()
    if SERVICE == "checkout-service":
        pool = _pool
        if pool is None:
            raise HTTPException(status_code=503, detail="checkout connection pool is not ready")
        try:
            with pool.connection(timeout=1) as connection:
                connection.execute("SELECT 1")
        except Exception as error:
            structured_log("ERROR", "checkout database health failed", error=type(error).__name__)
            raise HTTPException(status_code=503, detail="checkout database unavailable") from error
    structured_log("INFO", "health check passed")
    return {"status": "healthy", "service": SERVICE}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/checkout")
def checkout() -> dict[str, str]:
    REQUESTS.labels(SERVICE, "/checkout").inc()
    if SERVICE == "checkout-service":
        pool = _pool
        if pool is None:
            raise HTTPException(status_code=503, detail="checkout connection pool is not ready")
        try:
            with pool.connection(timeout=1) as connection:
                connection.execute("SELECT 1")
        except Exception as error:
            structured_log("ERROR", "checkout request failed", error=type(error).__name__)
            raise HTTPException(status_code=503, detail="checkout database unavailable") from error
    structured_log("INFO", "demo request accepted", route="/checkout")
    return {"status": "accepted", "service": SERVICE}


def _burn_cpu(duration_seconds: int) -> None:
    CPU_INJECTION_ACTIVE.labels(SERVICE).set(1)
    deadline = time.monotonic() + duration_seconds
    value = 0
    while time.monotonic() < deadline:
        value = (value * 33 + 17) % 1_000_003
    CPU_INJECTION_ACTIVE.labels(SERVICE).set(0)
    structured_log("INFO", "cpu_spike injection completed", checksum=value)


def _grow_memory(target_mb: int) -> None:
    chunk_size = 16 * 1024 * 1024
    held = 0
    try:
        while held < target_mb:
            with _memory_lock:
                _memory_holds.append(bytearray(chunk_size))
            held += chunk_size // (1024 * 1024)
            time.sleep(0.1)
    except MemoryError:
        structured_log("ERROR", "memory_leak_oom reached process allocation limit", held_mb=held)
        return
    OOM_INJECTIONS.labels(SERVICE).inc()
    structured_log("ERROR", "memory_leak_oom injected", held_mb=held)


def _crash_service() -> None:
    time.sleep(0.2)
    structured_log("ERROR", "service_crash injected", exit_code=137)
    os._exit(137)


def _exhaust_database_pool(duration_seconds: int) -> None:
    if _pool is None:
        structured_log("ERROR", "db_pool_exhaustion unavailable outside checkout-service")
        return
    pool = _pool
    acquired = []
    try:
        for _ in range(POOL_SIZE):
            acquired.append(pool.getconn(timeout=2))
        DB_POOL_WAITERS.set(1)
        extra = None
        try:
            extra = pool.getconn(timeout=0.25)
        except PoolTimeout:
            structured_log("WARN", "db_pool_exhaustion injected", pool_size=POOL_SIZE)
        finally:
            DB_POOL_WAITERS.set(0)
            if extra is not None:
                pool.putconn(extra)
        time.sleep(duration_seconds)
    except Exception as error:
        structured_log("ERROR", "db_pool_exhaustion injection failed", error=type(error).__name__)
    finally:
        for connection in acquired:
            pool.putconn(connection)


def _launch_injection(scenario: str, target: Callable[..., None], args: tuple[object, ...]) -> None:
    persistent = scenario == "memory_leak_oom"
    with _injection_lock:
        if scenario in _active_injections:
            raise HTTPException(status_code=409, detail=f"{scenario} injection is already active")
        _active_injections.add(scenario)

    def run() -> None:
        try:
            target(*args)
        finally:
            if not persistent:
                with _injection_lock:
                    _active_injections.discard(scenario)

    threading.Thread(target=run, daemon=True).start()


@app.post("/inject/{scenario}", status_code=202)
def inject_failure(
    scenario: Literal["cpu_spike", "memory_leak_oom", "db_pool_exhaustion", "service_crash"],
    payload: InjectionRequest,
    x_demo_token: str = Header(default=""),
) -> dict[str, str]:
    if x_demo_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Missing or invalid demo token")
    if scenario not in {
        "cpu_spike",
        "memory_leak_oom",
        "db_pool_exhaustion",
        "service_crash",
    }:
        raise HTTPException(status_code=422, detail="Scenario is outside the failure catalogue")
    if scenario == "db_pool_exhaustion" and SERVICE != "checkout-service":
        raise HTTPException(status_code=409, detail="db_pool_exhaustion targets checkout-service")
    REQUESTS.labels(SERVICE, f"/inject/{scenario}").inc()
    structured_log("WARN", "fault injection requested", scenario=scenario, ground_truth=scenario)
    if scenario == "cpu_spike":
        _launch_injection(scenario, _burn_cpu, (payload.duration_seconds,))
    elif scenario == "memory_leak_oom":
        _launch_injection(scenario, _grow_memory, (payload.memory_mb,))
    elif scenario == "db_pool_exhaustion":
        _launch_injection(scenario, _exhaust_database_pool, (payload.duration_seconds,))
    else:
        _launch_injection(scenario, _crash_service, ())
    return {"accepted": "true", "service": SERVICE, "ground_truth": scenario}
