"""Pydantic validation shared by the new API and contract tests."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RootCause = Literal["cpu_spike", "memory_leak_oom", "db_pool_exhaustion", "service_crash"]
Action = Literal["restart_service", "scale_to_n", "set_config_and_recreate"]


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    root_cause: RootCause
    confidence: float = Field(ge=0, le=1)
    evidence: list[str] = Field(min_length=1)


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Action
    parameters: dict[str, object]
    predicted_success: float = Field(ge=0, le=1)


class Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    actual_success: bool
    predicted_success: float = Field(ge=0, le=1)
    observed_at: datetime
    root_cause: RootCause
    action: Action
    calibrated_success: float = Field(ge=0, le=1)
    brier_score: float = Field(ge=0, le=1)
    sample_count: int = Field(ge=1)


def evidence_is_grounded(diagnosis: Diagnosis, supplied_evidence: list[str]) -> bool:
    """Require every cited item to match an item supplied to the model."""
    return all(item in supplied_evidence for item in diagnosis.evidence)
