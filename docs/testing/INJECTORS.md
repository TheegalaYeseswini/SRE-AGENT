# Demo fault injectors

The three demo services are external to the agent API. `checkout-service` uses PostgreSQL and a bounded connection pool; `catalog-service` and `payment-service` provide independent HTTP targets. Each exposes `/metrics`, a health endpoint, and structured logs sent to stdout and Loki. Prometheus scrapes all three and cAdvisor.

The closed ground-truth catalogue is `cpu_spike`, `memory_leak_oom`, `db_pool_exhaustion`, and `service_crash`. The local injector CLI sends authenticated requests and prints the catalogue label:

```powershell
cd C:\Users\HP\OneDrive\Documents\GitHub\SRE-AGENT
python scripts/inject_failure.py cpu_spike --service checkout-service --duration 20
python scripts/inject_failure.py memory_leak_oom --service checkout-service --memory-mb 768
python scripts/inject_failure.py db_pool_exhaustion --service checkout-service --duration 20
python scripts/inject_failure.py service_crash --service catalog-service
```

The memory injector intentionally exceeds the demo container's 512 MiB memory limit by default and may cause Docker to restart that service. Run these only against the local Compose demo. Restart a crashed service with `docker compose restart catalog-service`; a memory test may require `docker compose restart checkout-service`. A diagnosis/evidence capture and detector-to-incident integration still need to be connected before these injectors form the complete SRE pipeline.

Docker-dependent executions are NOT_RUN on the current host; the Compose service definitions and pure configuration/catalogue tests are reviewable, while timing, OOM behavior, Loki delivery, and cAdvisor access require a Docker host.
