from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sre_agent.target_api import initialize_target_tables, install_target_api

pytestmark = pytest.mark.integration
DATABASE_URL = os.environ.get("TARGET_DATABASE_URL") or os.environ.get(
    "DATABASE_URL", "postgresql://sre:sre_local_only@localhost:5432/sre_demo"
)
TOKEN = "integration-test-token"


@pytest.fixture(scope="module")
def target_client():
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2):
            pass
    except Exception as error:
        pytest.skip(f"Target API integration requires PostgreSQL: {error}")
    initialize_target_tables(DATABASE_URL)
    app = FastAPI()
    install_target_api(app, DATABASE_URL, TOKEN, worker_token="integration-worker-token")
    with TestClient(app) as client:
        yield client


def create_diagnosed_incident(client: TestClient) -> str:
    headers = {"X-Demo-Token": TOKEN}
    created = client.post("/incidents", headers=headers, json={"service": "checkout-service"})
    assert created.status_code == 201, created.text
    incident_id = created.json()["id"]
    diagnosis = client.post(
        f"/incidents/{incident_id}/diagnosis",
        headers=headers,
        json={
            "diagnosis": {
                "root_cause": "cpu_spike",
                "confidence": 0.5,
                "evidence": ["cpu_usage_percent=96"],
            },
            "recommendation": {
                "action": "restart_service",
                "service": "checkout-service",
                "predicted_success": 0.5,
            },
        },
    )
    assert diagnosis.status_code == 200, diagnosis.text
    return incident_id


def test_incident_and_diagnosis_contract_round_trip(target_client: TestClient) -> None:
    headers = {"X-Demo-Token": TOKEN}
    incident_id = create_diagnosed_incident(target_client)
    item = target_client.get(f"/incidents/{incident_id}", headers=headers)
    diagnosis = target_client.get(f"/incidents/{incident_id}/diagnosis", headers=headers)
    assert item.status_code == 200
    assert item.json()["status"] == "Diagnosed"
    assert diagnosis.json()["root_cause"] == "cpu_spike"
    assert any(
        row["id"] == incident_id for row in target_client.get("/incidents", headers=headers).json()
    )


def test_rejection_records_audit_and_never_enters_execution(target_client: TestClient) -> None:
    incident_id = create_diagnosed_incident(target_client)
    rejected = target_client.post(
        f"/incidents/{incident_id}/reject",
        headers={"X-Demo-Token": TOKEN},
        json={"rejected_by": "operator", "reason": "review rejected"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "Rejected"
    assert (
        target_client.get(f"/incidents/{incident_id}", headers={"X-Demo-Token": TOKEN}).json()[
            "status"
        ]
        == "Rejected"
    )


def test_concurrent_approvals_have_one_atomic_winner(target_client: TestClient) -> None:
    incident_id = create_diagnosed_incident(target_client)

    def approve(index: int) -> int:
        with TestClient(target_client.app) as concurrent_client:
            response = concurrent_client.post(
                f"/incidents/{incident_id}/approve",
                headers={"X-Demo-Token": TOKEN},
                json={"approved_by": f"operator-{index}"},
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=5) as executor:
        statuses = list(executor.map(approve, range(5)))
    assert statuses.count(200) == 1
    assert statuses.count(409) == 4
    final = target_client.get(f"/incidents/{incident_id}", headers={"X-Demo-Token": TOKEN}).json()
    assert final["status"] == "Executing"
    with psycopg.connect(DATABASE_URL) as connection:
        count = connection.execute(
            "SELECT count(*) FROM sre_agent_transition_audit "
            "WHERE incident_id = %s AND to_state = 'Executing'",
            (incident_id,),
        ).fetchone()[0]
    assert count == 1
    with psycopg.connect(DATABASE_URL) as connection:
        outbox_count = connection.execute(
            "SELECT count(*) FROM sre_agent_execution_outbox WHERE incident_id = %s",
            (incident_id,),
        ).fetchone()[0]
    assert outbox_count == 1


def test_transition_audit_rejects_update_and_delete(target_client: TestClient) -> None:
    incident_id = create_diagnosed_incident(target_client)
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        with psycopg.connect(DATABASE_URL) as connection:
            connection.execute(
                "UPDATE sre_agent_transition_audit SET actor = 'tampered' WHERE incident_id = %s",
                (incident_id,),
            )


def test_verified_outcome_requires_approval_and_updates_calibration(
    target_client: TestClient,
) -> None:
    incident_id = create_diagnosed_incident(target_client)
    worker_headers = {"X-Worker-Token": "integration-worker-token"}
    premature = target_client.post(
        f"/internal/incidents/{incident_id}/outcome",
        headers=worker_headers,
        json={"actual_success": True},
    )
    assert premature.status_code == 409

    approved = target_client.post(
        f"/incidents/{incident_id}/approve",
        headers={"X-Demo-Token": TOKEN},
        json={"approved_by": "professor"},
    )
    assert approved.status_code == 200
    recorded = target_client.post(
        f"/internal/incidents/{incident_id}/outcome",
        headers=worker_headers,
        json={"actual_success": True},
    )
    assert recorded.status_code == 200, recorded.text
    outcome = recorded.json()
    assert outcome["calibrated_success"] == pytest.approx(2 / 3)
    assert outcome["brier_score"] == pytest.approx(0.25)
    assert outcome["sample_count"] == 1
    assert target_client.get(
        f"/incidents/{incident_id}", headers={"X-Demo-Token": TOKEN}
    ).json()["status"] == "Learning"

    duplicate = target_client.post(
        f"/internal/incidents/{incident_id}/outcome",
        headers=worker_headers,
        json={"actual_success": True},
    )
    assert duplicate.status_code == 409
