#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE="$ROOT/week1-sample-app/docker-compose.yml"
TIMEOUT_SECONDS="${INSTALL_TIMEOUT_SECONDS:-120}"

command -v docker >/dev/null 2>&1 || {
  echo "BLOCKED: Docker CLI is required for the clean installation test." >&2
  exit 2
}
docker compose version >/dev/null
docker compose -f "$COMPOSE" up -d --wait --wait-timeout "$TIMEOUT_SECONDS"
docker compose -f "$COMPOSE" ps

command -v curl >/dev/null 2>&1 || {
  echo "BLOCKED: curl is required to check the API health endpoint." >&2
  exit 2
}
curl --fail --retry 10 --retry-delay 2 http://localhost:8000/health
echo "Installation health check passed."
