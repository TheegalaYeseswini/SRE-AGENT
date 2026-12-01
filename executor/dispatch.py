"""Redis Queue publishing for the PostgreSQL transactional outbox."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

import psycopg

LOGGER = logging.getLogger(__name__)


def dispatch_pending(database_url: str, queue: Any) -> int:
    """Publish pending outbox rows with deterministic, duplicate-safe RQ job IDs."""
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            """SELECT incident_id FROM sre_agent_execution_outbox
               WHERE dispatched_at IS NULL ORDER BY created_at LIMIT 25"""
        ).fetchall()

    dispatched = 0
    for (incident_id,) in rows:
        job_id = f"incident-{incident_id}"
        try:
            queue.enqueue(
                "executor.tasks.execute_approved_incident",
                str(incident_id),
                job_id=job_id,
                unique=True,
                job_timeout=int(os.environ.get("EXECUTION_JOB_TIMEOUT_SECONDS", "420")),
                result_ttl=86_400,
            )
        except Exception as error:
            if type(error).__name__ != "DuplicateJobError":
                raise
            LOGGER.info("outbox incident already queued", extra={"incident_id": str(incident_id)})
        with psycopg.connect(database_url) as connection:
            connection.execute(
                """UPDATE sre_agent_execution_outbox
                   SET dispatched_at = COALESCE(dispatched_at, NOW()),
                       dispatch_attempts = dispatch_attempts + 1
                   WHERE incident_id = %s""",
                (incident_id,),
            )
        dispatched += 1
    return dispatched


def dispatch_stale_executions(database_url: str, queue: Any) -> int:
    """Requeue stale approved intents; execution's PostgreSQL advisory lock deduplicates work."""
    stale_after = int(os.environ.get("EXECUTION_STALE_AFTER_SECONDS", "420"))
    bucket_seconds = max(stale_after, 60)
    bucket = int(time.time() // bucket_seconds)
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            """SELECT id FROM sre_agent_incidents
               WHERE status = 'Executing'
                 AND updated_at < NOW() - (%s * INTERVAL '1 second')
               ORDER BY updated_at LIMIT 25""",
            (stale_after,),
        ).fetchall()
    dispatched = 0
    for (incident_id,) in rows:
        try:
            queue.enqueue(
                "executor.tasks.execute_approved_incident",
                str(incident_id),
                job_id=f"reconcile-{incident_id}-{bucket}",
                unique=True,
                job_timeout=int(os.environ.get("EXECUTION_JOB_TIMEOUT_SECONDS", "420")),
                result_ttl=bucket_seconds,
            )
            dispatched += 1
        except Exception as error:
            if type(error).__name__ != "DuplicateJobError":
                raise
            LOGGER.debug("reconciliation already queued", extra={"incident_id": str(incident_id)})
    return dispatched
