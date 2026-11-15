import os
import asyncio
from contextlib import asynccontextmanager

import psycopg
import redis
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from week2 import active_faults, initialize_week2_tables, install_week2

DATABASE_URL = os.environ["DATABASE_URL"]
REDIS_URL = os.environ["REDIS_URL"]
DEMO_API_TOKEN = os.environ.get("DEMO_API_TOKEN", "local-dev-token")
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")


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
    yield


app = FastAPI(title="SRE Agent Sample API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)
install_week2(app, DATABASE_URL, DEMO_API_TOKEN, PROMETHEUS_URL)


def require_demo_auth(x_demo_token: str = Header(default="")):
    """Local-only placeholder for the future authentication integration."""
    if x_demo_token != DEMO_API_TOKEN:
        raise HTTPException(status_code=401, detail="Missing or invalid demo token")
    return "local-demo-user"


@app.get("/health")
def health():
    if "database_unavailable" in active_faults:
        raise HTTPException(status_code=503, detail="Database fault is active")
    if "cache_unavailable" in active_faults:
        raise HTTPException(status_code=503, detail="Cache fault is active")
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2) as connection:
            connection.execute("SELECT 1")
        redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2)
        redis_client.ping()
        return {"status": "healthy", "database": "ok", "cache": "ok"}
    except Exception as error:
        raise HTTPException(status_code=503, detail="A dependency is unavailable") from error


@app.get("/api/summary")
async def summary(_user: str = Depends(require_demo_auth)):
    try:
        if "api_latency" in active_faults:
            await asyncio.sleep(2)
        if "api_error_spike" in active_faults:
            raise HTTPException(status_code=500, detail="Injected API error spike")
        if "database_unavailable" in active_faults:
            raise HTTPException(status_code=503, detail="Injected database dependency failure")
        if "cache_unavailable" in active_faults:
            raise HTTPException(status_code=503, detail="Injected cache dependency failure")
        with psycopg.connect(DATABASE_URL, connect_timeout=2) as connection:
            row = connection.execute(
                "SELECT name FROM demo_items ORDER BY id LIMIT 1"
            ).fetchone()
        redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2)
        redis_client.set("sre-demo:last-read", row[0], ex=60)
        cached_value = redis_client.get("sre-demo:last-read")
        return {"message": row[0], "cached": cached_value.decode("utf-8")}
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="A dependency is unavailable") from error
