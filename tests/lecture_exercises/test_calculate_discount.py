import pytest

from tests.lecture_exercises.calculate_discount import calculate_discount


@pytest.mark.parametrize(
    "category,price,expected",
    [
        ("A", 100, 80),
        ("B", 100, 90),
        ("C", 100, 95),
        ("A", 0, 0),
    ],
)
@pytest.mark.ai_generated
def test_valid_categories_and_boundary_price(category: str, price: float, expected: float) -> None:
    assert calculate_discount(category, price) == expected


@pytest.mark.parametrize("category", ["", "D"])
def test_unknown_category(category: str) -> None:
    with pytest.raises(ValueError):
        calculate_discount(category, 10)


def test_negative_price_rejected() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_discount("A", -0.01)
