import json
from datetime import UTC, datetime
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from sre_agent.contracts import Diagnosis, Outcome, Recommendation, evidence_is_grounded


def test_valid_diagnosis_and_grounded_evidence() -> None:
    diagnosis = Diagnosis(root_cause="cpu_spike", confidence=0.8, evidence=["cpu=99%"])
    assert evidence_is_grounded(diagnosis, ["cpu=99%", "latency=12ms"])
    assert not evidence_is_grounded(diagnosis, ["latency=12ms"])


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_diagnosis_confidence_out_of_bounds(confidence: float) -> None:
    with pytest.raises(ValidationError):
        Diagnosis(root_cause="cpu_spike", confidence=confidence, evidence=["x"])


@pytest.mark.parametrize("root_cause", ["unknown", "api_error_spike", ""])
def test_diagnosis_rejects_unknown_catalogue_values(root_cause: str) -> None:
    with pytest.raises(ValidationError):
        Diagnosis(root_cause=root_cause, confidence=0.5, evidence=["x"])


def test_malformed_or_empty_diagnosis_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Diagnosis.model_validate({"root_cause": "cpu_spike", "confidence": 0.5})
    with pytest.raises(ValidationError):
        Diagnosis(root_cause="cpu_spike", confidence=0.5, evidence=[])


def test_recommendation_closed_action_allowlist() -> None:
    recommendation = Recommendation(
        action="restart_service", parameters={"service": "checkout"}, predicted_success=0.7
    )
    assert recommendation.action == "restart_service"
    with pytest.raises(ValidationError):
        Recommendation(action="run_shell", parameters={}, predicted_success=0.7)


def test_extra_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Diagnosis.model_validate(
            {"root_cause": "cpu_spike", "confidence": 0.5, "evidence": ["x"], "thought": "secret"}
        )


def test_outcome_response_matches_authoritative_json_schema() -> None:
    outcome = Outcome(
        incident_id="incident-1",
        actual_success=True,
        predicted_success=0.7,
        observed_at=datetime.now(UTC),
        root_cause="cpu_spike",
        action="restart_service",
        calibrated_success=2 / 3,
        brier_score=0.09,
        sample_count=1,
    )
    schema_path = Path(__file__).parents[2] / "contracts" / "outcome.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(outcome.model_dump(mode="json"), schema)


def test_outcome_rejects_probability_bounds_and_empty_samples() -> None:
    payload = {
        "incident_id": "incident-1",
        "actual_success": True,
        "predicted_success": 0.7,
        "observed_at": datetime.now(UTC),
        "root_cause": "cpu_spike",
        "action": "restart_service",
        "calibrated_success": 2 / 3,
        "brier_score": 0.09,
        "sample_count": 1,
    }
    with pytest.raises(ValidationError):
        Outcome.model_validate({**payload, "brier_score": 1.1})
    with pytest.raises(ValidationError):
        Outcome.model_validate({**payload, "sample_count": 0})
