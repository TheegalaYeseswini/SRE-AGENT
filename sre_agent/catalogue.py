"""Closed injected-failure catalogue for the target SRE pipeline."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FailureScenario:
    root_cause: str
    description: str
    primary_metric: str


FAILURE_CATALOGUE: dict[str, FailureScenario] = {
    "cpu_spike": FailureScenario(
        "cpu_spike", "CPU saturation from a repeatable busy workload", "cpu_usage_percent"
    ),
    "memory_leak_oom": FailureScenario(
        "memory_leak_oom", "Memory growth ending in an out-of-memory event", "memory_usage_percent"
    ),
    "db_pool_exhaustion": FailureScenario(
        "db_pool_exhaustion",
        "Database connections exhausted by bounded requests",
        "db_pool_waiters",
    ),
    "service_crash": FailureScenario(
        "service_crash", "Service process unavailable after a controlled crash", "service_up"
    ),
}


ROOT_CAUSES = frozenset(FAILURE_CATALOGUE)
