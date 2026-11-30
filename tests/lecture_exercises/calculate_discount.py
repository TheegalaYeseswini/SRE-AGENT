"""Lecture exercise: category discount applied to a price."""


def calculate_discount(category: str, price: float) -> float:
    """Apply the repository's explicit demo rates: A 20%, B 10%, C 5%."""
    discounts = {"A": 0.20, "B": 0.10, "C": 0.05}
    if category not in discounts:
        raise ValueError(f"unknown category: {category}")
    if price < 0:
        raise ValueError("price cannot be negative")
    return price * (1 - discounts[category])
