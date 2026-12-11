import os
import asyncio
from contextlib import asynccontextmanager

import psycopg
import redis
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from week2 import (
    active_faults,
    get_active_run_id,
    initialize_week2_tables,
    install_week2,
)
from week3 import (
    initialize_week3_tables,
    install_week3,
    record_app_log,
)
from week4_5 import (
    ACTIVE_ML_MODEL,
    initialize_week4_5_tables,
    install_week4_5,
)
from week6_7 import install_week6_7

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://sre:sre_local_only@localhost:5432/sre_demo"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
DEMO_API_TOKEN = os.environ.get("DEMO_API_TOKEN", "local-dev-token")
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")
LOKI_URL = os.environ.get("LOKI_URL", "http://localhost:3100")


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS demo_items "
            "(id SERIAL PRIMARY KEY, name TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO demo_items (name) "
            "SELECT 'sample service is running' "
            "WHERE NOT EXISTS (SELECT 1 FROM demo_items)"
        )
    initialize_week2_tables(DATABASE_URL)
    initialize_week3_tables(DATABASE_URL)
    initialize_week4_5_tables(DATABASE_URL)
    yield


app = FastAPI(title="SRE Agent Sample API (Weeks 1-5)", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)
install_week2(app, DATABASE_URL, DEMO_API_TOKEN, PROMETHEUS_URL)
install_week3(app, DATABASE_URL, DEMO_API_TOKEN, PROMETHEUS_URL, LOKI_URL)
install_week4_5(app, DATABASE_URL, DEMO_API_TOKEN, PROMETHEUS_URL, LOKI_URL)
install_week6_7(
    app,
    DATABASE_URL,
    DEMO_API_TOKEN,
    lambda: ACTIVE_ML_MODEL["metrics"] if ACTIVE_ML_MODEL["trained"] else {},
)

def require_demo_auth(x_demo_token: str = Header(default="")):
    """Local-only placeholder for the future authentication integration."""
    if x_demo_token != DEMO_API_TOKEN:
        raise HTTPException(status_code=401, detail="Missing or invalid demo token")
    return "local-demo-user"


@app.get("/health")
def health():
    run_id = get_active_run_id()
    if "database_unavailable" in active_faults:
        record_app_log(
            database_url=DATABASE_URL,
            loki_url=LOKI_URL,
            level="ERROR",
            component="database",
            evidence_id="log-db-health-fail",
            message="Health check failed: PostgreSQL connection refused or timed out on db:5432",
            route="/health",
            run_id=run_id,
        )
        raise HTTPException(status_code=503, detail="Database health check failed")
    if "cache_unavailable" in active_faults:
        record_app_log(
            database_url=DATABASE_URL,
            loki_url=LOKI_URL,
            level="ERROR",
            component="cache",
            evidence_id="log-cache-health-fail",
            message="Health check failed: Redis ping timed out on cache:6379",
            route="/health",
            run_id=run_id,
        )
        raise HTTPException(status_code=503, detail="Cache health check failed")
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2) as connection:
            connection.execute("SELECT 1")
        redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2)
        redis_client.ping()
        return {"status": "healthy", "database": "ok", "cache": "ok"}
    except Exception as error:
        record_app_log(
            database_url=DATABASE_URL,
            loki_url=LOKI_URL,
            level="ERROR",
            component="api",
            evidence_id="log-dependency-exception",
            message=f"Health check dependency failure: {error}",
            route="/health",
            run_id=run_id,
        )
        raise HTTPException(status_code=503, detail="A dependency is unavailable") from error


# Mount the dashboard last so API routes keep precedence. The Render image
# includes this directory; local Compose continues serving it through Nginx.
frontend_dir = "/app/frontend"
if os.path.isdir(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


@app.get("/api/summary")
async def summary(
    fast_sim: bool = Query(default=False, description="Fast simulation mode for batch evaluation"),
    _user: str = Depends(require_demo_auth),
):
    run_id = get_active_run_id()
    try:
        if "api_latency" in active_faults:
            delay_sec = 0.05 if fast_sim else 2.0
            await asyncio.sleep(delay_sec)
            record_app_log(
                database_url=DATABASE_URL,
                loki_url=LOKI_URL,
                level="WARN",
                component="api",
                evidence_id="log-api-slow-route",
                message="GET /api/summary took 2004ms (exceeds 180ms normal baseline; upstream DB/cache healthy)",
                route="/api/summary",
                run_id=run_id,
            )
        if "api_error_spike" in active_faults:
            record_app_log(
                database_url=DATABASE_URL,
                loki_url=LOKI_URL,
                level="ERROR",
                component="api",
                evidence_id="log-api-unhandled-500",
                message="Unhandled RuntimeError in route handler GET /api/summary: worker serialization failure (HTTP 500)",
                route="/api/summary",
                run_id=run_id,
            )
            raise HTTPException(status_code=500, detail="Internal API handler error (500)")
        if "database_unavailable" in active_faults:
            record_app_log(
                database_url=DATABASE_URL,
                loki_url=LOKI_URL,
                level="ERROR",
                component="database",
                evidence_id="log-db-conn-error",
                message="OperationalError: connection to PostgreSQL server at db:5432 failed: timeout expired (HTTP 503)",
                route="/api/summary",
                run_id=run_id,
            )
            raise HTTPException(status_code=503, detail="Database dependency unavailable (503)")
        if "cache_unavailable" in active_faults:
            record_app_log(
                database_url=DATABASE_URL,
                loki_url=LOKI_URL,
                level="ERROR",
                component="cache",
                evidence_id="log-cache-conn-error",
                message="RedisError: Timeout reading from socket cache:6379 during key set/get sre-demo:last-read (HTTP 503)",
                route="/api/summary",
                run_id=run_id,
            )
            raise HTTPException(status_code=503, detail="Cache dependency unavailable (503)")

        with psycopg.connect(DATABASE_URL, connect_timeout=2) as connection:
            row = connection.execute(
                "SELECT name FROM demo_items ORDER BY id LIMIT 1"
            ).fetchone()
        redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2)
        redis_client.set("sre-demo:last-read", row[0], ex=60)
        cached_value = redis_client.get("sre-demo:last-read")
        record_app_log(
            database_url=DATABASE_URL,
            loki_url=LOKI_URL,
            level="INFO",
            component="api",
            evidence_id="log-api-ok",
            message="GET /api/summary completed normally (DB read + Redis cache hit)",
            route="/api/summary",
            run_id=run_id,
        )
        return {"message": row[0], "cached": cached_value.decode("utf-8")}
    except HTTPException:
        raise
    except Exception as error:
        record_app_log(
            database_url=DATABASE_URL,
            loki_url=LOKI_URL,
            level="ERROR",
            component="api",
            evidence_id="log-unexpected-error",
            message=f"Unexpected error in /api/summary: {error}",
            route="/api/summary",
            run_id=run_id,
        )
        raise HTTPException(status_code=503, detail="A dependency is unavailable") from error
