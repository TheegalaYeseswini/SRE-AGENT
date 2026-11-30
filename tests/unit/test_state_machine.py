import pytest

from sre_agent.state_machine import TRANSITIONS, State, transition


@pytest.mark.smoke
@pytest.mark.regression_subset
def test_approved_path_and_rejection_path():
    path = [State.IDLE, State.INVESTIGATING, State.DIAGNOSED, State.EXECUTING,
            State.RESOLVED, State.LEARNING]
    assert all(transition(a, b) == b for a, b in zip(path, path[1:], strict=False))
    assert transition(State.REJECTED, State.CLOSED) is State.CLOSED
    assert transition(State.REJECTED, State.DIAGNOSED) is State.DIAGNOSED


@pytest.mark.parametrize("source,target", [(State.IDLE, State.EXECUTING),
                                              (State.DIAGNOSED, State.RESOLVED),
                                              (State.LEARNING, State.IDLE)])
def test_illegal_transitions_rejected(source, target):
    with pytest.raises(ValueError):
        transition(source, target)


def test_state_graph_has_terminal_learning_and_closed_states():
    assert TRANSITIONS[State.LEARNING] == frozenset()
    assert TRANSITIONS[State.CLOSED] == frozenset()
