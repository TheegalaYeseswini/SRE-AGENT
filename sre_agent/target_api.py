"""PostgreSQL-backed incident API with atomic human approval and audit history."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Literal, cast

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from .calibration import BetaEstimate
from .contracts import Action, Diagnosis, Outcome
from .remediation import RemediationCandidate, parse_candidate
from .state_machine import State, transition

ROOT_CAUSE_CHECK = "'cpu_spike', 'memory_leak_oom', 'db_pool_exhaustion', 'service_crash'"
STATE_CHECK = (
    "'Idle', 'Investigating', 'Diagnosed', 'Executing', 'Resolved', 'Failed', "
    "'Learning', 'Rejected', 'Closed', 'Expired'"
)


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: Literal["checkout-service", "catalog-service", "payment-service"]


class DiagnosisSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diagnosis: Diagnosis
    recommendation: RemediationCandidate


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved_by: str = Field(min_length=1, max_length=100)


class RejectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rejected_by: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=500)


class VerifiedOutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actual_success: bool


def initialize_target_tables(database_url: str) -> None:
    """Create target incident and append-only audit tables in PostgreSQL."""
    with psycopg.connect(database_url) as connection:
        connection.execute(
            f"""CREATE TABLE IF NOT EXISTS sre_agent_incidents (
                id UUID PRIMARY KEY,
                service TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ({STATE_CHECK})),
                root_cause TEXT CHECK (root_cause IS NULL OR root_cause IN ({ROOT_CAUSE_CHECK})),
                diagnosis JSONB,
                recommendation JSONB,
                approval JSONB,
                rejection JSONB,
                outcome JSONB,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            f"""CREATE TABLE IF NOT EXISTS sre_agent_outcome_observations (
                incident_id UUID PRIMARY KEY REFERENCES sre_agent_incidents(id),
                root_cause TEXT NOT NULL CHECK (root_cause IN ({ROOT_CAUSE_CHECK})),
                action TEXT NOT NULL CHECK (action IN (
                    'restart_service', 'scale_to_n', 'set_config_and_recreate'
                )),
                predicted_success DOUBLE PRECISION NOT NULL
                    CHECK (predicted_success >= 0 AND predicted_success <= 1),
                actual_success BOOLEAN NOT NULL,
                observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS sre_agent_execution_outbox (
                incident_id UUID PRIMARY KEY REFERENCES sre_agent_incidents(id),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                dispatched_at TIMESTAMPTZ,
                dispatch_attempts INTEGER NOT NULL DEFAULT 0
            )"""
        )
        connection.execute(
            """CREATE INDEX IF NOT EXISTS sre_agent_outcome_calibration_idx
               ON sre_agent_outcome_observations (root_cause, action)"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS sre_agent_transition_audit (
                id BIGSERIAL PRIMARY KEY,
                incident_id UUID NOT NULL REFERENCES sre_agent_incidents(id),
                from_state TEXT,
                to_state TEXT NOT NULL,
                actor TEXT NOT NULL,
                details JSONB NOT NULL DEFAULT '{}'::jsonb,
                occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )"""
        )
        connection.execute(
            """CREATE OR REPLACE FUNCTION sre_agent_reject_audit_mutation()
               RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN RAISE EXCEPTION 'transition audit is append-only'; END;
               $$"""
        )
        connection.execute(
            "DROP TRIGGER IF EXISTS sre_agent_audit_no_update ON sre_agent_transition_audit"
        )
        connection.execute(
            "DROP TRIGGER IF EXISTS sre_agent_audit_no_delete ON sre_agent_transition_audit"
        )
        connection.execute(
            """CREATE TRIGGER sre_agent_audit_no_update
               BEFORE UPDATE ON sre_agent_transition_audit
               FOR EACH ROW EXECUTE FUNCTION sre_agent_reject_audit_mutation()"""
        )
        connection.execute(
            """CREATE TRIGGER sre_agent_audit_no_delete
               BEFORE DELETE ON sre_agent_transition_audit
               FOR EACH ROW EXECUTE FUNCTION sre_agent_reject_audit_mutation()"""
        )


def _incident_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    return {
        "id": str(row[0]),
        "service": row[1],
        "status": row[2],
        "root_cause": row[3],
        "diagnosis": row[4],
        "recommendation": row[5],
        "approval": row[6],
        "rejection": row[7],
        "outcome": row[8],
        "created_at": row[9].isoformat(),
        "updated_at": row[10].isoformat(),
    }


def install_target_api(
    app: FastAPI,
    database_url: str,
    demo_token: str | None = None,
    *,
    include_health: bool = True,
    worker_token: str | None = None,
) -> None:
    """Register target routes. Schema creation is explicitly controlled by app lifespan."""
    token = (
        demo_token
        if demo_token is not None
        else os.environ.get("DEMO_API_TOKEN", "local-demo-token")
    )
    execution_token = worker_token or os.environ.get("SRE_WORKER_TOKEN", "local-worker-token")

    def require_demo_token(x_demo_token: str = Header(default="")) -> str:
        if x_demo_token != token:
            raise HTTPException(status_code=401, detail="Missing or invalid demo token")
        return "local-demo-user"

    def require_worker_token(x_worker_token: str = Header(default="")) -> str:
        if x_worker_token != execution_token:
            raise HTTPException(status_code=401, detail="Missing or invalid worker token")
        return "verified-worker"

    @app.post("/incidents", status_code=201)
    def create_incident(
        payload: IncidentCreate, actor: str = Depends(require_demo_token)
    ) -> dict[str, Any]:
        incident_id = uuid.uuid4()
        previous = State.IDLE
        next_state = transition(previous, State.INVESTIGATING)
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                """INSERT INTO sre_agent_incidents (id, service, status)
                   VALUES (%s, %s, %s)
                   RETURNING id, service, status, root_cause, diagnosis, recommendation,
                             approval, rejection, outcome, created_at, updated_at""",
                (incident_id, payload.service, next_state.value),
            ).fetchone()
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    incident_id,
                    previous.value,
                    next_state.value,
                    actor,
                    Jsonb({"event": "detected"}),
                ),
            )
        if row is None:
            raise HTTPException(status_code=500, detail="Incident insert returned no row")
        return _incident_dict(row)

    @app.post("/incidents/{incident_id}/diagnosis", status_code=200)
    def submit_diagnosis(
        incident_id: uuid.UUID,
        payload: DiagnosisSubmission,
        actor: str = Depends(require_demo_token),
    ) -> dict[str, Any]:
        candidate = parse_candidate(payload.recommendation.model_dump(mode="json"))
        diagnosis = payload.diagnosis
        recommendation = candidate.as_recommendation()
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT status FROM sre_agent_incidents WHERE id = %s FOR UPDATE",
                (incident_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Incident not found")
            current = State(row[0])
            try:
                target = transition(current, State.DIAGNOSED)
            except ValueError as error:
                raise HTTPException(status_code=409, detail=str(error)) from error
            connection.execute(
                """UPDATE sre_agent_incidents
                   SET status = %s, root_cause = %s, diagnosis = %s,
                       recommendation = %s, updated_at = NOW()
                   WHERE id = %s""",
                (
                    target.value,
                    diagnosis.root_cause,
                    Jsonb(diagnosis.model_dump(mode="json")),
                    Jsonb(recommendation.model_dump(mode="json")),
                    incident_id,
                ),
            )
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (incident_id, current.value, target.value, actor, Jsonb({"event": "diagnosed"})),
            )
            result = connection.execute(
                """SELECT id, service, status, root_cause, diagnosis, recommendation,
                          approval, rejection, outcome, created_at, updated_at
                   FROM sre_agent_incidents WHERE id = %s""",
                (incident_id,),
            ).fetchone()
        if result is None:
            raise HTTPException(status_code=500, detail="Diagnosis update returned no row")
        return _incident_dict(result)

    @app.get("/incidents/{incident_id}/diagnosis")
    def get_diagnosis(
        incident_id: uuid.UUID, _actor: str = Depends(require_demo_token)
    ) -> dict[str, Any]:
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT diagnosis FROM sre_agent_incidents WHERE id = %s", (incident_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        if row[0] is None:
            raise HTTPException(status_code=404, detail="Diagnosis is not available")
        return cast(dict[str, Any], row[0])

    @app.post("/incidents/{incident_id}/approve")
    def approve_incident(
        incident_id: uuid.UUID,
        payload: ApprovalRequest,
        _actor: str = Depends(require_demo_token),
    ) -> dict[str, Any]:
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT status, recommendation FROM sre_agent_incidents WHERE id = %s FOR UPDATE",
                (incident_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Incident not found")
            if row[0] != State.DIAGNOSED.value:
                raise HTTPException(status_code=409, detail="Incident is not awaiting approval")
            if row[1] is None:
                raise HTTPException(
                    status_code=409, detail="Incident has no remediation recommendation"
                )
            try:
                recommendation = RecommendationModel.model_validate(row[1])
                parse_candidate(
                    {
                        "action": recommendation.action,
                        **recommendation.parameters,
                        "predicted_success": recommendation.predicted_success,
                    }
                )
            except ValueError as error:
                raise HTTPException(
                    status_code=403, detail="Stored action violates the closed allow-list"
                ) from error
            next_state = transition(State.DIAGNOSED, State.EXECUTING)
            approval = {
                "approved_by": payload.approved_by,
                "approved_at": datetime.now(timezone.utc).isoformat(),
            }
            connection.execute(
                """UPDATE sre_agent_incidents
                   SET status = %s, approval = %s, updated_at = NOW() WHERE id = %s""",
                (next_state.value, Jsonb(approval), incident_id),
            )
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    incident_id,
                    State.DIAGNOSED.value,
                    next_state.value,
                    payload.approved_by,
                    Jsonb({"event": "human_approval_intent", "recommendation": row[1]}),
                ),
            )
            connection.execute(
                """INSERT INTO sre_agent_execution_outbox (incident_id)
                   VALUES (%s) ON CONFLICT (incident_id) DO NOTHING""",
                (incident_id,),
            )
        return {"incident_id": str(incident_id), "status": next_state.value, "approval": approval}

    @app.post("/incidents/{incident_id}/reject")
    def reject_incident(
        incident_id: uuid.UUID,
        payload: RejectionRequest,
        _actor: str = Depends(require_demo_token),
    ) -> dict[str, Any]:
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                "SELECT status FROM sre_agent_incidents WHERE id = %s FOR UPDATE", (incident_id,)
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Incident not found")
            if row[0] != State.DIAGNOSED.value:
                raise HTTPException(status_code=409, detail="Incident is not awaiting a decision")
            next_state = transition(State.DIAGNOSED, State.REJECTED)
            rejection = {
                "rejected_by": payload.rejected_by,
                "reason": payload.reason,
                "rejected_at": datetime.now(timezone.utc).isoformat(),
            }
            connection.execute(
                """UPDATE sre_agent_incidents
                   SET status = %s, rejection = %s, updated_at = NOW() WHERE id = %s""",
                (next_state.value, Jsonb(rejection), incident_id),
            )
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    incident_id,
                    State.DIAGNOSED.value,
                    next_state.value,
                    payload.rejected_by,
                    Jsonb({"event": "human_rejection", "reason": payload.reason}),
                ),
            )
        return {"incident_id": str(incident_id), "status": next_state.value, "rejection": rejection}

    @app.post("/internal/incidents/{incident_id}/outcome", response_model=Outcome)
    def record_verified_outcome(
        incident_id: uuid.UUID,
        payload: VerifiedOutcomeRequest,
        actor: str = Depends(require_worker_token),
    ) -> dict[str, Any]:
        """Atomically persist verified outcome and update its Beta/Brier calibration."""
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                """SELECT status, root_cause, recommendation, approval
                   FROM sre_agent_incidents WHERE id = %s FOR UPDATE""",
                (incident_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Incident not found")
            if row[0] != State.EXECUTING.value:
                raise HTTPException(
                    status_code=409, detail="Incident is not awaiting verification"
                )
            if row[3] is None:
                raise HTTPException(
                    status_code=403, detail="Outcome requires recorded human approval"
                )
            if row[1] is None or row[2] is None:
                raise HTTPException(
                    status_code=409, detail="Incident lacks diagnosis or recommendation"
                )
            recommendation = RecommendationModel.model_validate(row[2])
            action = recommendation.action
            predicted = recommendation.predicted_success
            cause = str(row[1])

            observed = connection.execute(
                """INSERT INTO sre_agent_outcome_observations
                   (incident_id, root_cause, action, predicted_success, actual_success)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (incident_id) DO NOTHING
                   RETURNING observed_at""",
                (incident_id, cause, action, predicted, payload.actual_success),
            ).fetchone()
            if observed is None:
                raise HTTPException(status_code=409, detail="Outcome was already recorded")

            counts = connection.execute(
                """SELECT count(*) FILTER (WHERE actual_success),
                          count(*) FILTER (WHERE NOT actual_success),
                          avg(power(predicted_success - actual_success::int, 2))
                   FROM sre_agent_outcome_observations
                   WHERE root_cause = %s AND action = %s""",
                (cause, action),
            ).fetchone()
            if counts is None:
                raise HTTPException(
                    status_code=500,
                    detail="Outcome calibration query returned no row",
                )
            estimate = BetaEstimate(successes=counts[0], failures=counts[1])
            score = float(counts[2])
            outcome = Outcome.model_validate({
                "incident_id": str(incident_id),
                "actual_success": payload.actual_success,
                "predicted_success": predicted,
                "observed_at": observed[0],
                "root_cause": cause,
                "action": action,
                "calibrated_success": estimate.probability,
                "brier_score": score,
                "sample_count": counts[0] + counts[1],
            }).model_dump(mode="json")
            terminal = transition(
                State.EXECUTING,
                State.RESOLVED if payload.actual_success else State.FAILED,
            )
            connection.execute(
                """UPDATE sre_agent_incidents SET status = %s, outcome = %s, updated_at = NOW()
                   WHERE id = %s""",
                (terminal.value, Jsonb(outcome), incident_id),
            )
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    incident_id,
                    State.EXECUTING.value,
                    terminal.value,
                    actor,
                    Jsonb({"event": "verified_outcome", "outcome": outcome}),
                ),
            )
            learning = transition(terminal, State.LEARNING)
            connection.execute(
                "UPDATE sre_agent_incidents SET status = %s, updated_at = NOW() WHERE id = %s",
                (learning.value, incident_id),
            )
            connection.execute(
                """INSERT INTO sre_agent_transition_audit
                   (incident_id, from_state, to_state, actor, details)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    incident_id,
                    terminal.value,
                    learning.value,
                    actor,
                    Jsonb({"event": "calibration_updated", "outcome": outcome}),
                ),
            )
        return outcome

    @app.get("/incidents/{incident_id}")
    def get_incident(
        incident_id: uuid.UUID, _actor: str = Depends(require_demo_token)
    ) -> dict[str, Any]:
        with psycopg.connect(database_url) as connection:
            row = connection.execute(
                """SELECT id, service, status, root_cause, diagnosis, recommendation,
                          approval, rejection, outcome, created_at, updated_at
                   FROM sre_agent_incidents WHERE id = %s""",
                (incident_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        return _incident_dict(row)

    @app.get("/incidents")
    def list_incidents(_actor: str = Depends(require_demo_token)) -> list[dict[str, Any]]:
        with psycopg.connect(database_url) as connection:
            rows = connection.execute(
                """SELECT id, service, status, root_cause, diagnosis, recommendation,
                          approval, rejection, outcome, created_at, updated_at
                   FROM sre_agent_incidents ORDER BY created_at DESC LIMIT 100"""
            ).fetchall()
        return [_incident_dict(row) for row in rows]

    if include_health:

        @app.get("/health")
        def target_health() -> dict[str, str]:
            try:
                with psycopg.connect(database_url, connect_timeout=2) as connection:
                    connection.execute("SELECT 1")
                return {"status": "healthy", "database": "ok"}
            except Exception as error:
                raise HTTPException(status_code=503, detail="Database unavailable") from error


class RecommendationModel(BaseModel):
    """Internal compact parser for a recommendation persisted in JSONB."""

    model_config = ConfigDict(extra="forbid")

    action: Action
    parameters: dict[str, Any]
    predicted_success: float = Field(ge=0, le=1)
