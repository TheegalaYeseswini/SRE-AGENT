"""Closed, parameter-validated, idempotent remediation candidate allow-list."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .contracts import Action, Recommendation

DEMO_SERVICES = frozenset({"checkout-service", "catalog-service", "payment-service"})


class RemediationCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Action
    service: str = Field(min_length=1)
    replicas: int | None = Field(default=None, ge=1, le=5)
    config_key: str | None = None
    config_value: int | None = Field(default=None, ge=1, le=100)
    predicted_success: float = Field(ge=0, le=1)

    def as_recommendation(self) -> Recommendation:
        validate_candidate(self)
        parameters: dict[str, Any] = {"service": self.service}
        if self.replicas is not None:
            parameters["replicas"] = self.replicas
        if self.config_key is not None:
            parameters["config_key"] = self.config_key
        if self.config_value is not None:
            parameters["config_value"] = self.config_value
        return Recommendation(
            action=self.action,
            parameters=parameters,
            predicted_success=self.predicted_success,
        )


def validate_candidate(candidate: RemediationCandidate) -> None:
    if candidate.service not in DEMO_SERVICES:
        raise ValueError("service is outside the demo service allow-list")
    if candidate.action == "restart_service":
        if (
            candidate.replicas is not None
            or candidate.config_key is not None
            or candidate.config_value is not None
        ):
            raise ValueError("restart_service accepts only a service")
    elif candidate.action == "scale_to_n":
        if (
            candidate.replicas is None
            or candidate.config_key is not None
            or candidate.config_value is not None
        ):
            raise ValueError("scale_to_n requires replicas from 1 through 5 only")
    elif candidate.action == "set_config_and_recreate":
        if candidate.service != "checkout-service":
            raise ValueError("set_config_and_recreate is limited to checkout-service")
        if candidate.config_key != "db_pool_size" or candidate.config_value is None:
            raise ValueError("only db_pool_size with a value from 1 through 100 is supported")
        if candidate.replicas is not None:
            raise ValueError("set_config_and_recreate does not accept replicas")
    else:  # Keeps a defensive rejection if Action's literal is ever widened.
        raise ValueError("action is outside the remediation allow-list")


def parse_candidate(payload: object) -> RemediationCandidate:
    """Validate request shape and semantic constraints before any executor sees it."""
    candidate = RemediationCandidate.model_validate(payload)
    validate_candidate(candidate)
    return candidate


__all__ = ["DEMO_SERVICES", "RemediationCandidate", "ValidationError", "parse_candidate"]
