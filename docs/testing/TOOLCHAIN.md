# Toolchain

| Tool | Use |
|---|---|
| pytest / coverage.py | Automated tests and statement/branch coverage |
| Ruff / mypy / Bandit | Python linting, static typing, security checks before tests |
| Semgrep | Optional security rules when installed in CI |
| ESLint / `tsc` | Frontend lint and TypeScript type checking |
| Playwright | Dashboard browser end-to-end tests |
| Postman / Newman | API collection and contract assertions |
| GitHub Actions | Ordered static gates, test levels, scheduled regression |
| Docker / Compose | Reproducible demo stack and installation tests |
| Mermaid | Versioned architecture and test-flow models |
| Grafana | Operational metrics visualization |
| OpenTelemetry / Sentry | Optional; not configured in current project |

The toolchain is open source/free. Unavailable tools are reported as blocked or not run, not simulated as successful.
