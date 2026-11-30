import pytest
from pydantic import ValidationError

from sre_agent.contracts import Diagnosis, Recommendation, evidence_is_grounded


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
        Diagnosis.model_validate({
            "root_cause": "cpu_spike", "confidence": 0.5, "evidence": ["x"], "thought": "secret"
        })
