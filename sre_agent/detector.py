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
    ewma_z_score: float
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
        baseline_mean: float | None = None
        baseline_std: float | None = None
        if len(samples) < 2:
            z = float(value >= cold_start_limit)
            ewma_z = 0.0
        else:
            mean = 0.0
            sum_squared_deviations = 0.0
            for count, sample in enumerate(samples, start=1):
                delta = sample - mean
                mean += delta / count
                sum_squared_deviations += delta * (sample - mean)
            variance = sum_squared_deviations / len(samples)
            baseline_mean = mean
            baseline_std = sqrt(variance)
            z = (value - mean) / max(baseline_std, self.std_floor)
        self.ewma = (
            value
            if self.ewma is None
            else self.alpha * value + (1 - self.alpha) * self.ewma
        )
        if baseline_mean is not None and baseline_std is not None:
            ewma_std = max(
                baseline_std * sqrt(self.alpha / (2 - self.alpha)), self.std_floor
            )
            ewma_z = (self.ewma - baseline_mean) / ewma_std
        # Static limits stay active after cold start as a hard safety boundary.
        breach = z >= self.threshold or ewma_z >= self.threshold or value >= cold_start_limit
        self.consecutive = self.consecutive + 1 if breach else 0
        self.window.add(value)
        return Detection(self.consecutive >= self.k, z, self.ewma, ewma_z, self.consecutive)
