import pytest

from tests.lecture_exercises.path_count import path_upper_bound


def test_200_loop_path_bound_exact_arithmetic() -> None:
    result = path_upper_bound(5, 200)
    assert result == 5**200
    assert len(str(result)) == 140
    assert result == int(
        "62230152778611417071440640537801242405902521687211671331011166147896988340353834411839448231257136169569665895551224821247160434722900390625"
    )


@pytest.mark.parametrize("branches,iterations", [(0, 2), (2, -1)])
def test_invalid_path_bound_inputs(branches: int, iterations: int) -> None:
    with pytest.raises(ValueError):
        path_upper_bound(branches, iterations)
