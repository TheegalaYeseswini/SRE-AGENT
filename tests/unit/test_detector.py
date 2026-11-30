import pytest

from sre_agent.detector import RollingDetector, RollingWindow


def test_window_empty_partial_full_and_wraparound():
    window = RollingWindow(3)
    assert window.snapshot() == ()
    window.add(1)
    assert window.snapshot() == (1.0,)
    window.add(2)
    window.add(3)
    assert window.snapshot() == (1.0, 2.0, 3.0)
    window.add(4)
    assert window.snapshot() == (2.0, 3.0, 4.0)


@pytest.mark.smoke
@pytest.mark.regression_subset
def test_cold_start_requires_three_breaches():
    """ANOM-003 regression: static thresholds remain active beyond warm-up."""
    detector = RollingDetector(k=3, threshold=3, std_floor=1)
    assert not detector.observe(3.01, cold_start_limit=3).breached
    assert not detector.observe(3.01, cold_start_limit=3).breached
    assert detector.observe(3.01, cold_start_limit=3).breached


@pytest.mark.parametrize("value,expected", [(2.99, False), (3.00, True), (3.01, True)])
def test_cold_start_boundary(value, expected):
    result = RollingDetector(k=1).observe(value, cold_start_limit=3.0)
    assert result.breached is expected


def test_zero_variance_uses_std_floor():
    detector = RollingDetector(k=1, threshold=3, std_floor=1)
    detector.observe(5, cold_start_limit=99)
    detector.observe(5, cold_start_limit=99)
    assert detector.observe(8, cold_start_limit=99).z_score == 3


def test_invalid_detector_config_is_rejected():
    with pytest.raises(ValueError):
        RollingDetector(k=0)
    with pytest.raises(ValueError):
        RollingWindow(0)
