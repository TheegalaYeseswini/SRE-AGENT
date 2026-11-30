"""Execution-path upper-bound arithmetic from Software_Testing.pdf."""


def path_upper_bound(branches_per_iteration: int, iterations: int) -> int:
    if branches_per_iteration < 1 or iterations < 0:
        raise ValueError("branches must be positive and iterations nonnegative")
    return int(branches_per_iteration**iterations)
