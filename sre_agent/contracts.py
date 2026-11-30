"""Pydantic validation shared by the new API and contract tests."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RootCause = Literal[
    "cpu_spike", "memory_leak_oom", "db_pool_exhaustion", "service_crash"
]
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


def evidence_is_grounded(diagnosis: Diagnosis, supplied_evidence: list[str]) -> bool:
    """Require every cited item to match an item supplied to the model."""
    return all(item in supplied_evidence for item in diagnosis.evidence)
