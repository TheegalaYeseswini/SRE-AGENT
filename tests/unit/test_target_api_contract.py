from fastapi import FastAPI
from fastapi.testclient import TestClient

from sre_agent.target_api import install_target_api


def make_client() -> TestClient:
    app = FastAPI()
    install_target_api(app, "postgresql://unused", "contract-test-token")
    return TestClient(app)


def test_openapi_exposes_target_api_routes() -> None:
    schema = make_client().get("/openapi.json").json()
    assert {
        "/incidents",
        "/incidents/{incident_id}",
        "/incidents/{incident_id}/diagnosis",
        "/incidents/{incident_id}/approve",
        "/incidents/{incident_id}/reject",
        "/health",
    } <= set(schema["paths"])


def test_create_requires_demo_token_without_connecting_to_database() -> None:
    response = make_client().post("/incidents", json={"service": "checkout-service"})
    assert response.status_code == 401


def test_invalid_service_is_rejected_by_request_contract() -> None:
    response = make_client().post(
        "/incidents",
        headers={"X-Demo-Token": "contract-test-token"},
        json={"service": "production-database"},
    )
    assert response.status_code == 422


def test_invalid_action_is_rejected_before_any_storage_call() -> None:
    app = FastAPI()
    install_target_api(app, "postgresql://unused", "contract-test-token")
    response = TestClient(app).post(
        "/incidents/00000000-0000-0000-0000-000000000001/diagnosis",
        headers={"X-Demo-Token": "contract-test-token"},
        json={
            "diagnosis": {"root_cause": "cpu_spike", "confidence": 0.5, "evidence": ["cpu high"]},
            "recommendation": {
                "action": "run_shell",
                "service": "checkout-service",
                "predicted_success": 0.5,
            },
        },
    )
    assert response.status_code == 422
