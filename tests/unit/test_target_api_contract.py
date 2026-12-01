import pytest
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from sre_agent.target_api import DiagnosisSubmission, IncidentCreate, install_target_api


def make_app() -> FastAPI:
    app = FastAPI()
    install_target_api(app, "postgresql://unused", "contract-test-token")
    return app


def test_openapi_exposes_target_api_routes() -> None:
    schema = make_app().openapi()
    assert {
        "/incidents",
        "/incidents/{incident_id}",
        "/incidents/{incident_id}/diagnosis",
        "/incidents/{incident_id}/approve",
        "/incidents/{incident_id}/reject",
        "/internal/incidents/{incident_id}/outcome",
        "/health",
    } <= set(schema["paths"])


def test_create_requires_demo_token_without_connecting_to_database() -> None:
    route = next(route for route in make_app().routes if route.path == "/incidents")
    auth_dependency = route.dependant.dependencies[0].call
    with pytest.raises(HTTPException) as error:
        auth_dependency("")
    assert error.value.status_code == 401


def test_invalid_service_is_rejected_by_request_contract() -> None:
    with pytest.raises(ValidationError):
        IncidentCreate.model_validate({"service": "production-database"})


def test_invalid_action_is_rejected_before_any_storage_call() -> None:
    with pytest.raises(ValidationError):
        DiagnosisSubmission.model_validate(
            {
            "diagnosis": {"root_cause": "cpu_spike", "confidence": 0.5, "evidence": ["cpu high"]},
            "recommendation": {
                "action": "run_shell",
                "service": "checkout-service",
                "predicted_success": 0.5,
            },
            }
        )


def test_worker_outcome_route_rejects_missing_worker_token() -> None:
    route_path = "/internal/incidents/{incident_id}/outcome"
    route = next(
        route for route in make_app().routes if route.path == route_path
    )
    auth_dependency = route.dependant.dependencies[0].call
    with pytest.raises(HTTPException) as error:
        auth_dependency("")
    assert error.value.status_code == 401
