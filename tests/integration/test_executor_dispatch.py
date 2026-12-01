from __future__ import annotations

import os
import uuid

import psycopg
import pytest
from redis import Redis
from rq import Queue
from rq.job import Job

from executor.dispatch import dispatch_pending, dispatch_stale_executions
from sre_agent.target_api import initialize_target_tables

pytestmark = pytest.mark.integration
DATABASE_URL = os.environ.get(
    "TARGET_DATABASE_URL", "postgresql://sre:sre_local_only@localhost:5432/sre_demo"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")


@pytest.fixture
def queue_and_services():
    redis = Redis.from_url(REDIS_URL)
    try:
        redis.ping()
        with psycopg.connect(DATABASE_URL, connect_timeout=2):
            pass
    except Exception as error:
        pytest.skip(f"Outbox integration requires PostgreSQL and Redis: {error}")
    initialize_target_tables(DATABASE_URL)
    queue = Queue(f"test-executor-{uuid.uuid4().hex}", connection=redis)
    yield queue, redis
    queue.empty()


def insert_outbox_intent(*, stale: bool) -> uuid.UUID:
    incident_id = uuid.uuid4()
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            """INSERT INTO sre_agent_incidents (id, service, status, approval)
               VALUES (%s, 'checkout-service', 'Executing', '{"approved_by":"test"}')""",
            (incident_id,),
        )
        connection.execute(
            "INSERT INTO sre_agent_execution_outbox (incident_id) VALUES (%s)",
            (incident_id,),
        )
        if stale:
            connection.execute(
                """UPDATE sre_agent_incidents
                   SET updated_at = NOW() - INTERVAL '20 minutes' WHERE id = %s""",
                (incident_id,),
            )
    return incident_id


def test_pending_outbox_publishes_one_stable_rq_job(queue_and_services) -> None:
    queue, redis = queue_and_services
    incident_id = insert_outbox_intent(stale=False)
    assert dispatch_pending(DATABASE_URL, queue) == 1
    assert dispatch_pending(DATABASE_URL, queue) == 0
    job = Job.fetch(f"incident-{incident_id}", connection=redis)
    assert job.args == (str(incident_id),)
    with psycopg.connect(DATABASE_URL) as connection:
        dispatched_at = connection.execute(
            "SELECT dispatched_at FROM sre_agent_execution_outbox WHERE incident_id = %s",
            (incident_id,),
        ).fetchone()[0]
    assert dispatched_at is not None


def test_stale_executing_intent_gets_a_unique_reconciliation_job(queue_and_services) -> None:
    queue, redis = queue_and_services
    incident_id = insert_outbox_intent(stale=True)
    assert dispatch_stale_executions(DATABASE_URL, queue) == 1
    jobs = queue.jobs
    assert len(jobs) == 1
    job = Job.fetch(jobs[0].id, connection=redis)
    assert job.args == (str(incident_id),)
    assert job.id.startswith(f"reconcile-{incident_id}-")
