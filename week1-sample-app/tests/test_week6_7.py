from week6_7 import _wilson, select_ucb_candidate


def candidate(action_id, allowed=True):
    return {"action_id": action_id, "safety_gate": {"allowed": allowed}}


def test_ucb_only_selects_approved_candidates_and_explores_unseen_actions():
    options = [candidate("known-success"), candidate("new-safe"), candidate("blocked", False)]
    chosen, scores = select_ucb_candidate(
        options,
        [{"action_id": "known-success", "success": True}],
    )
    assert chosen == "new-safe"
    assert {item["action_id"] for item in scores} == {"known-success", "new-safe"}
    assert next(item for item in scores if item["action_id"] == "new-safe")["exploration"] is True


def test_ucb_prefers_action_with_better_history_when_uncertainty_is_equal():
    options = [candidate("good"), candidate("bad")]
    history = [
        {"action_id": "good", "success": True},
        {"action_id": "good", "success": True},
        {"action_id": "bad", "success": False},
        {"action_id": "bad", "success": False},
    ]
    chosen, _ = select_ucb_candidate(options, history)
    assert chosen == "good"


def test_wilson_interval_reports_wide_uncertainty_for_small_samples():
    """ANOM-004 regression: the Wilson interval may clamp its upper bound to 1."""
    low, high = _wilson(2, 2)
    assert 0.3 < low < 0.5
    assert 0.8 < high <= 1.0
