"""Closed incident state graph; transition persistence is an adapter concern."""

from enum import StrEnum


class State(StrEnum):
    IDLE = "Idle"
    INVESTIGATING = "Investigating"
    DIAGNOSED = "Diagnosed"
    EXECUTING = "Executing"
    RESOLVED = "Resolved"
    FAILED = "Failed"
    LEARNING = "Learning"
    REJECTED = "Rejected"
    CLOSED = "Closed"
    EXPIRED = "Expired"


TRANSITIONS: dict[State, frozenset[State]] = {
    State.IDLE: frozenset({State.INVESTIGATING}),
    State.INVESTIGATING: frozenset({State.DIAGNOSED, State.FAILED}),
    State.DIAGNOSED: frozenset({State.EXECUTING, State.REJECTED, State.EXPIRED}),
    State.EXECUTING: frozenset({State.RESOLVED, State.FAILED}),
    State.RESOLVED: frozenset({State.LEARNING}),
    State.FAILED: frozenset({State.LEARNING}),
    State.LEARNING: frozenset(),
    State.REJECTED: frozenset({State.DIAGNOSED, State.CLOSED}),
    State.CLOSED: frozenset(),
    State.EXPIRED: frozenset({State.CLOSED}),
}


def transition(current: State, target: State) -> State:
    if target not in TRANSITIONS[current]:
        raise ValueError(f"illegal incident transition: {current} -> {target}")
    return target
