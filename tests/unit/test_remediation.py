import pytest
from pydantic import ValidationError

from sre_agent.remediation import parse_candidate


@pytest.mark.parametrize(
    "payload",
    [
        {"action": "restart_service", "service": "checkout-service", "predicted_success": 0.5},
        {
            "action": "scale_to_n",
            "service": "catalog-service",
            "replicas": 1,
            "predicted_success": 0.5,
        },
        {
            "action": "scale_to_n",
            "service": "payment-service",
            "replicas": 5,
            "predicted_success": 0.5,
        },
        {
            "action": "set_config_and_recreate",
            "service": "checkout-service",
            "config_key": "db_pool_size",
            "config_value": 1,
            "predicted_success": 0.5,
        },
        {
            "action": "set_config_and_recreate",
            "service": "checkout-service",
            "config_key": "db_pool_size",
            "config_value": 100,
            "predicted_success": 0.5,
        },
    ],
)
def test_allowlisted_action_boundaries(payload):
    candidate = parse_candidate(payload)
    assert candidate.as_recommendation().action == payload["action"]


@pytest.mark.parametrize(
    "payload",
    [
        {"action": "run_shell", "service": "checkout-service", "predicted_success": 0.5},
        {"action": "restart_service", "service": "prod-db", "predicted_success": 0.5},
        {
            "action": "scale_to_n",
            "service": "catalog-service",
            "replicas": 0,
            "predicted_success": 0.5,
        },
        {
            "action": "scale_to_n",
            "service": "catalog-service",
            "replicas": 6,
            "predicted_success": 0.5,
        },
        {
            "action": "set_config_and_recreate",
            "service": "checkout-service",
            "config_key": "secret_command",
            "config_value": 1,
            "predicted_success": 0.5,
        },
    ],
)
def test_unsafe_unknown_or_boundary_actions_rejected(payload):
    with pytest.raises((ValidationError, ValueError)):
        parse_candidate(payload)


def test_action_specific_extra_parameters_are_rejected():
    with pytest.raises(ValueError, match="accepts only a service"):
        parse_candidate(
            {
                "action": "restart_service",
                "service": "checkout-service",
                "replicas": 2,
                "predicted_success": 0.5,
            }
        )


def test_empty_and_malformed_recommendations_are_rejected():
    for payload in ({}, None, {"action": "restart_service"}):
        with pytest.raises((ValidationError, ValueError)):
            parse_candidate(payload)
