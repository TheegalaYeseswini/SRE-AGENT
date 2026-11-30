"""Small deterministic detector core; adapters supply real observations."""

from collections import deque
from dataclasses import dataclass, field
from math import sqrt


@dataclass
class RollingWindow:
    capacity: int
    values: deque[float] = field(init=False)

    def __post_init__(self) -> None:
        if self.capacity < 1:
            raise ValueError("capacity must be positive")
        self.values = deque(maxlen=self.capacity)

    def add(self, value: float) -> None:
        self.values.append(float(value))

    def snapshot(self) -> tuple[float, ...]:
        return tuple(self.values)


@dataclass(frozen=True)
class Detection:
    breached: bool
    z_score: float
    ewma: float
    consecutive: int


class RollingDetector:
    """Rolling z-score + EWMA detector with cold-start and consecutive breach rules."""

    def __init__(self, *, capacity: int = 20, k: int = 3, threshold: float = 3.0,
                 std_floor: float = 1.0, alpha: float = 0.3) -> None:
        if k < 1 or std_floor <= 0 or not 0 < alpha <= 1:
            raise ValueError("invalid detector configuration")
        self.window = RollingWindow(capacity)
        self.k = k
        self.threshold = threshold
        self.std_floor = std_floor
        self.alpha = alpha
        self.ewma: float | None = None
        self.consecutive = 0

    def observe(self, value: float, *, cold_start_limit: float) -> Detection:
        samples = self.window.snapshot()
        if len(samples) < 2:
            z = float(value >= cold_start_limit)
        else:
            mean = sum(samples) / len(samples)
            variance = sum((x - mean) ** 2 for x in samples) / len(samples)
            z = (value - mean) / max(sqrt(variance), self.std_floor)
        self.ewma = (
            value
            if self.ewma is None
            else self.alpha * value + (1 - self.alpha) * self.ewma
        )
        # Static limits stay active after cold start as a hard safety boundary.
        breach = z >= self.threshold or value >= cold_start_limit
        self.consecutive = self.consecutive + 1 if breach else 0
        self.window.add(value)
        return Detection(self.consecutive >= self.k, z, self.ewma, self.consecutive)
