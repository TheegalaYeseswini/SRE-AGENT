import pytest

from sre_agent.calibration import BetaEstimate, brier_score


def test_uniform_beta_prior_starts_at_half_and_updates():
    estimate = BetaEstimate()
    assert estimate.probability == 0.5
    assert estimate.observe(True).probability == pytest.approx(2 / 3)
    assert estimate.observe(False).probability == pytest.approx(1 / 3)


def test_outcome_counts_accumulate_without_mutating_previous_estimate():
    first = BetaEstimate().observe(True)
    second = first.observe(True).observe(False)
    assert (first.successes, first.failures) == (1, 0)
    assert (second.successes, second.failures) == (2, 1)
    assert second.probability == pytest.approx(3 / 5)


@pytest.mark.parametrize("args", [(-1, 0), (0, -1)])
def test_negative_counts_are_rejected(args):
    with pytest.raises(ValueError, match="non-negative"):
        BetaEstimate(successes=args[0], failures=args[1])


@pytest.mark.parametrize("prior", [(0, 1), (1, 0), (-1, 2)])
def test_nonpositive_prior_is_rejected(prior):
    with pytest.raises(ValueError, match="positive"):
        BetaEstimate(prior_alpha=prior[0], prior_beta=prior[1])


def test_brier_score_and_empty_sample():
    assert brier_score([(0.9, True), (0.2, False)]) == pytest.approx(0.025)
    assert brier_score([]) is None


def test_brier_score_rejects_out_of_range_probabilities():
    with pytest.raises(ValueError, match="within"):
        brier_score([(1.01, True)])
