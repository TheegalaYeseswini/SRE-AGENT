"""Repeatable detector microbenchmark; not an end-to-end NFR measurement."""

from __future__ import annotations

import cProfile
import math
import platform
import pstats
import statistics
import time
from io import StringIO

from sre_agent.detector import RollingDetector


def workload(samples: int = 2_000) -> None:
    detector = RollingDetector(capacity=20, k=3)
    for index in range(samples):
        value = 50.0 + math.sin(index / 10)
        detector.observe(value, cold_start_limit=10_000)


def percentile(values: list[float], quantile: float) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(quantile * len(ordered)) - 1]


def main() -> None:
    for _ in range(3):
        workload()
    timings = []
    for _ in range(20):
        start = time.perf_counter()
        workload()
        timings.append((time.perf_counter() - start) * 1_000)
    print(f"Python: {platform.python_version()} | OS: {platform.platform()}")
    print(
        f"N=20 runs, each 2,000 samples; median={statistics.median(timings):.3f}ms "
        f"p95={percentile(timings, 0.95):.3f}ms max={max(timings):.3f}ms"
    )
    profiler = cProfile.Profile()
    profiler.enable()
    workload()
    profiler.disable()
    output = StringIO()
    pstats.Stats(profiler, stream=output).strip_dirs().sort_stats("cumulative").print_stats(8)
    print(output.getvalue())


if __name__ == "__main__":
    main()
