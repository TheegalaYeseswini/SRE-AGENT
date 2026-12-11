# SRE Agent sample service (Weeks 1–7)

This small local stack demonstrates the request path:

```text
Browser → Nginx frontend → FastAPI → PostgreSQL + Redis
```

## Run it

From this directory, run:

```powershell
docker compose up --build
```

Then open `http://localhost:8080`, select **Check service**, and confirm the page shows a message from PostgreSQL and the cached value from Redis. The API health endpoint is at `http://localhost:8000/health`.

Stop the stack with `Ctrl+C`, then run `docker compose down`. To also remove the local database volume and its demo data, use `docker compose down -v`.

## Deploy to Render

The repository includes a Render Blueprint at [`../render.yaml`](../render.yaml). Push the repository to GitHub, then in Render choose **New → Blueprint**, connect the repository, and apply the Blueprint. It creates a Docker web service, PostgreSQL, and a private Redis-compatible Key Value service in Singapore. The dashboard and API share one public service URL. Enter a Gemini API key in the service environment if live Gemini diagnosis is wanted; without it, diagnosis uses the built-in analyzer.

This is a learning/demo deployment. The free PostgreSQL and Key Value plans are suitable for a short-lived demo, not durable production data. Prometheus and Loki are not provisioned by this Blueprint; the app still reports its in-process telemetry and database-backed logs. The browser contains the demo token by design, so it must not be treated as access control. Do not put real customer data or production actions behind this demo UI.

After the first deploy, open the web service URL and confirm `/health` reports both `database: ok` and `cache: ok`. Render's free PostgreSQL plan is temporary, so upgrade it and configure backups before relying on stored incident history.

## What each piece does

- `frontend/`: static page served by Nginx
- `api/`: FastAPI application; reads PostgreSQL and writes/reads Redis
- `db`: PostgreSQL stores the sample message
- `cache`: Redis stores the API's most recent read

The credentials and `X-Demo-Token` in `docker-compose.yml` are fixed demo-only values for this local exercise. The API is published on loopback only. Do not reuse the credentials or demo token outside the sample app or add real credentials to the repository.

The dashboard now reads latency and 5xx metrics from Prometheus. JSON contracts, mock telemetry, the diagnosis prompt, and learning reports live in `schemas/`, `examples/`, `prompts/`, and `docs/`.

## Week 1 learning checkpoints

- Identify the four containers and the network path between them.
- Explain why the API waits for the database health check.
- Use `docker compose ps` to inspect service state and `docker compose logs api` to read API logs.
- Compare the API's `/health` response with `/api/summary`.

## Week 2 observability

Start or refresh the full stack with `docker compose up --build -d`. Prometheus is at `http://localhost:9090`; Grafana is at `http://localhost:3000` with the local demo login `admin` / `local_grafana_only`. The data source and starter dashboard are provisioned from this project's files.

The API exposes Prometheus metrics at `/metrics`, a Prometheus-backed view at `/api/telemetry`, and evidence values at `/api/diagnosis/evidence`. The dashboard buttons activate reversible in-process faults and clear them. Fault events are written to PostgreSQL. The database/cache faults simulate dependency failures in the API and do not stop or modify those containers.

The demo API token and Grafana password are fixed local-learning values. Ports bind to loopback. Do not use these values outside the local demo.

## Tests
With Postgres and Redis running (`docker compose up -d db cache`): `pip install -r requirements-dev.txt && pytest tests`.
See `../REVIEW-FIXES.md` for what changed after the Week 1-5 review.
