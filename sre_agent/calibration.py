"""Outcome-calibrated success estimates using a Beta prior (no model runtime)."""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True, slots=True)
class BetaEstimate:
    successes: int = 0
    failures: int = 0
    prior_alpha: float = 1.0
    prior_beta: float = 1.0

    def __post_init__(self) -> None:
        if self.successes < 0 or self.failures < 0:
            raise ValueError("outcome counts must be non-negative")
        if self.prior_alpha <= 0 or self.prior_beta <= 0:
            raise ValueError("Beta prior parameters must be positive")

    @property
    def probability(self) -> float:
        """Posterior mean probability of success."""
        return (self.prior_alpha + self.successes) / (
            self.prior_alpha + self.prior_beta + self.successes + self.failures
        )

    def observe(self, succeeded: bool) -> "BetaEstimate":
        """Return updated immutable counts for one verified outcome."""
        return BetaEstimate(
            successes=self.successes + int(succeeded),
            failures=self.failures + int(not succeeded),
            prior_alpha=self.prior_alpha,
            prior_beta=self.prior_beta,
        )


def brier_score(observations: Iterable[tuple[float, bool]]) -> float | None:
    """Mean squared probability error; None when no verified outcomes exist."""
    total = 0.0
    count = 0
    for probability, succeeded in observations:
        if not 0.0 <= probability <= 1.0:
            raise ValueError("predicted probability must be within [0, 1]")
        total += (probability - float(succeeded)) ** 2
        count += 1
    return total / count if count else None
