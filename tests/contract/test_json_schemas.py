import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"


@pytest.mark.parametrize("filename", sorted(p.name for p in CONTRACTS.glob("*.schema.json")))
def test_schema_is_valid_and_rejects_extra_fields(filename: str) -> None:
    schema = json.loads((CONTRACTS / filename).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["additionalProperties"] is False


EXAMPLES: list[tuple[str, dict[str, object]]] = [
    (
        "diagnosis.schema.json",
        {"root_cause": "cpu_spike", "confidence": 0.8, "evidence": ["cpu high"]},
    ),
    (
        "recommendation.schema.json",
        {"action": "restart_service", "parameters": {}, "predicted_success": 0.6},
    ),
    (
        "approval.schema.json",
        {"approved_by": "operator", "approved_at": "2026-12-01T10:00:00Z", "decision": "approve"},
    ),
    (
        "outcome.schema.json",
        {
            "incident_id": "i-1",
            "actual_success": True,
            "predicted_success": 0.6,
            "observed_at": "2026-12-01T10:00:00Z",
            "root_cause": "cpu_spike",
            "action": "restart_service",
            "calibrated_success": 2 / 3,
            "brier_score": 0.16,
            "sample_count": 1,
        },
    ),
    (
        "incident.schema.json",
        {
            "id": "i-1",
            "service": "checkout",
            "status": "Idle",
            "created_at": "2026-12-01T10:00:00Z",
        },
    ),
]


@pytest.mark.parametrize("filename,valid", EXAMPLES)
def test_valid_contract_examples(filename: str, valid: dict[str, object]) -> None:
    schema = json.loads((CONTRACTS / filename).read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(valid)


@pytest.mark.parametrize("filename", sorted(p.name for p in CONTRACTS.glob("*.schema.json")))
def test_contracts_reject_empty_objects(filename: str) -> None:
    schema = json.loads((CONTRACTS / filename).read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate({})
