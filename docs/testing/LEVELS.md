# Test levels and V-Model

| Level | V-Model relation | Scope | Executor | Tools | Directory | CI |
|---|---|---|---|---|---|---|
| Unit | Detailed design | Small functions/classes, isolated | Developer | pytest, coverage | `tests/unit` | unit |
| Component | Component design | One module plus boundary adapters | Developer | pytest, schema validator | `tests/component` | component |
| Software Integration | Module architecture | Backend modules and contracts | Developer | pytest, Postgres/Redis | `tests/integration` | integration |
| System Integration | System architecture | Agent, telemetry, services, dashboard | Developer | Compose, Playwright | `tests/e2e` | compose-e2e |
| Functional (Black-Box) | Requirements | Observable SRS use cases | Developer | pytest, Newman | `tests/functional`, `postman` | functional |
| Performance | Nonfunctional requirements | latency, load, uptime | Developer | pytest, load generator | `tests/performance` | perf-on-demand |
| Acceptance | User requirements | Scripted professor demo | Client / course professor at demo | `make demo` | `docs/testing/ACCEPTANCE.md` | manual |
| Installation | Deployment design | Fresh checkout quickstart | Developer | Docker Compose, shell | `scripts/install_test.sh` | installation |
| System in Use | Operational feedback | Behavior during demo operation | User | dashboard, Grafana | `tests/system_in_use` | manual |

Unit tests verify one function or class in isolation. Component tests verify a cohesive module, its public interface, and its internal collaborators; their scope is larger and may use controlled dependencies. Acceptance tests ask whether user needs and acceptance criteria are met. System integration tests ask whether technical components interoperate; a technically integrated system can still fail user acceptance.
