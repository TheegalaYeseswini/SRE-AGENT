# SRE Agent local demo stack

This local Compose stack contains the course sample API plus the target agent API and three separately running demo services:

```text
Browser → React dashboard → FastAPI agent API → PostgreSQL
                                         ↘ Prometheus / Loki / cAdvisor
checkout-service → PostgreSQL
```

## Run it

Install Docker Desktop with Linux containers enabled. From this directory, run:

```powershell
Copy-Item ..\.env.example .env
docker compose up --build
```

Then open the React incident dashboard at `http://localhost:8080`. The agent API and interactive OpenAPI page are at `http://localhost:8000/health` and `http://localhost:8000/docs`. Prometheus, Grafana, and Loki are at `http://localhost:9090`, `http://localhost:3000`, and `http://localhost:3100` respectively. The local Grafana demo login is `admin` / `local_grafana_only`.

Stop the stack with `Ctrl+C`, then run `docker compose down`. To also remove the local database volume and its demo data, use `docker compose down -v`.

## What each piece does

- `../dashboard/`: React incident dashboard served by Nginx; polls the agent API
- `api/`: FastAPI course and agent APIs; reads PostgreSQL and Redis
- `db`: PostgreSQL stores the sample message
- `cache`: Redis stores the API's most recent read
- `executor`: Redis Queue worker; it alone mounts the Docker socket and executes only approved allow-listed actions
- `checkout-service`, `catalog-service`, `payment-service`: separately running instrumented demo services
- `prometheus`, `loki`, `cadvisor`, `grafana`: local metrics, log, container monitoring, and visualization stack

The `.env.example` values are demo-only defaults. The API is published on loopback only. Do not reuse the credentials or demo token outside the sample app or add real credentials to the repository.

The dashboard polls incidents and telemetry from the API; it does not access PostgreSQL directly. JSON contracts, prompts, and learning reports live in `schemas/`, `examples/`, `prompts/`, and `docs/`.

## Week 1 learning checkpoints

- Identify the four containers and the network path between them.
- Explain why the API waits for the database health check.
- Use `docker compose ps` to inspect service state and `docker compose logs api` to read API logs.
- Compare the API's `/health` response with `/api/summary`.

## Week 2 observability

Start or refresh the full stack with `docker compose up --build -d`. Prometheus is at `http://localhost:9090`; Grafana is at `http://localhost:3000` with the local demo login `admin` / `local_grafana_only`. The data source and starter dashboard are provisioned from this project's files.

The API exposes Prometheus metrics at `/metrics` and a telemetry view at `/api/telemetry`. Each demo service exposes `/health` and `/metrics`, writes structured logs to stdout and Loki, and is scraped by Prometheus. The target fault injectors have explicit ground-truth labels and run only against these demo services.

From the repository root, inject a catalogue fault with the local Python 3.12 installation and the demo-only token:

```powershell
$env:DEMO_API_TOKEN = "local-dev-token"
python scripts/inject_failure.py cpu_spike --service checkout-service --duration 20
python scripts/inject_failure.py db_pool_exhaustion --service checkout-service --duration 20
python scripts/inject_failure.py memory_leak_oom --service checkout-service --memory-mb 768
python scripts/inject_failure.py service_crash --service catalog-service
```

The memory scenario intentionally exceeds the checkout container's 512 MiB limit and may cause a restart. Injectors expose repeatable ground-truth labels; incident detection still needs to be connected to automatic incident creation. Approved recommendations enter the transactional outbox and executor queue; recovery uses service health checks and a configurable verification window.

The demo API token and Grafana password are fixed local-learning values. Ports bind to loopback. Do not use these values outside the local demo.

## Tests
With Postgres and Redis running (`docker compose up -d db cache`): `pip install -r requirements-dev.txt && pytest tests`.
See `../REVIEW-FIXES.md` for what changed after the Week 1-5 review.
