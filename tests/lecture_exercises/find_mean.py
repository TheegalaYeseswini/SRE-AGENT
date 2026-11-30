"""Mean of positive scores; empty input represents no scores found in file."""


def find_mean(scores: list[float] | None) -> float | str:
    if scores is None:
        raise FileNotFoundError("No scores found in file")
    sum_of_scores = 0.0
    number_of_scores = 0
    for score in scores:
        if score > 0.0:
            sum_of_scores += score
            number_of_scores += 1
    if number_of_scores > 0:
        return sum_of_scores / number_of_scores
    return "No scores found in file"
