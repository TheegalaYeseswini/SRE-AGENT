import pytest

from tests.lecture_exercises.find_mean import find_mean


@pytest.mark.parametrize(
    "scores,expected",
    [
        ([], "No scores found in file"),
        ([1, 2, 3], 2),
        ([-1, -2], "No scores found in file"),
        ([-4, 2, 4], 3),
    ],
)
def test_find_mean_equivalence_classes(scores: list[float], expected: float | str) -> None:
    assert find_mean(scores) == expected


def test_missing_file_branch() -> None:
    with pytest.raises(FileNotFoundError, match="No scores found in file"):
        find_mean(None)
