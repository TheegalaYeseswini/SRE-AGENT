"""Mean of positive scores; empty input represents no scores found in file."""


def find_mean(scores: list[float] | None) -> float | None:
    if scores is None:
        raise FileNotFoundError("No scores found in file")
    positives = [score for score in scores if score > 0]
    if not positives:
        return None
    return sum(positives) / len(positives)
