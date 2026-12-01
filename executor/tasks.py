"""Approved action execution and health-check verification jobs."""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from typing import Any

import docker  # type: ignore[import-untyped]
import psycopg

from executor.actions import execute_candidate, wait_until_healthy

LOGGER = logging.getLogger(__name__)


def _candidate_from_recommendation(recommendation: dict[str, Any]) -> dict[str, Any]:
    parameters = recommendation.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("stored recommendation parameters must be an object")
    return {
        "action": recommendation.get("action"),
        **parameters,
        "predicted_success": recommendation.get("predicted_success"),
    }


def _report_outcome(incident_id: str, actual_success: bool) -> None:
    token = os.environ["SRE_WORKER_TOKEN"]
    endpoint = (
        f"{os.environ.get('API_BASE_URL', 'http://api:8000').rstrip('/')}/internal/incidents/"
        f"{incident_id}/outcome"
    )
    request = urllib.request.Request(
        endpoint,
        data=json.dumps({"actual_success": actual_success}).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Worker-Token": token},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10):  # nosec B310: configured internal API URL
        pass


def execute_approved_incident(incident_id: str) -> None:
    """Execute only an approved, persisted intent and report measured health outcome."""
    database_url = os.environ["DATABASE_URL"]
    with psycopg.connect(database_url) as guard:
        acquired = guard.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (incident_id,)
        ).fetchone()
        if acquired is None or not acquired[0]:
            LOGGER.info("incident execution is already claimed", extra={"incident_id": incident_id})
            return
        guard.commit()
        try:
            with psycopg.connect(database_url) as connection:
                row = connection.execute(
                    """SELECT status, approval, recommendation
                       FROM sre_agent_incidents WHERE id = %s""",
                    (incident_id,),
                ).fetchone()
            if row is None or row[0] != "Executing" or row[1] is None or row[2] is None:
                LOGGER.error(
                    "execution intent lacks approved Executing incident",
                    extra={"incident_id": incident_id},
                )
                return

            actual_success = False
            try:
                payload = _candidate_from_recommendation(row[2])
                client = docker.from_env()
                try:
                    affected = execute_candidate(client, payload)
                    timeout = int(os.environ.get("VERIFICATION_WINDOW_SECONDS", "300"))
                    actual_success = wait_until_healthy(client, affected, timeout)
                finally:
                    client.close()
            except Exception:
                LOGGER.exception(
                    "approved action or recovery verification failed",
                    extra={"incident_id": incident_id},
                )

            _report_outcome(incident_id, actual_success)
        finally:
            guard.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", (incident_id,))
