"""Finishing order and paired summary metrics."""
import math

def classify(a: dict, b: dict) -> int:
    """Return 1 when A wins, -1 when B wins and 0 for an exact tie."""
    ka = (a["laps"], -a["finish_s"])
    kb = (b["laps"], -b["finish_s"])
    return (ka > kb) - (ka < kb)

def wilson(successes: int, n: int) -> tuple[float, float]:
    """95% Wilson confidence interval for a binomial proportion."""
    if n <= 0: raise ValueError("n must be positive")
    z = 1.959963984540054
    p = successes / n
    d = 1 + z*z/n
    center = (p + z*z/(2*n))/d
    margin = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return center-margin, center+margin

def paired_summary(a: list[dict], b: list[dict]) -> dict:
    """Summarize classified paired outcomes."""
    if not a or len(a) != len(b): raise ValueError("Expected nonempty paired results")
    outcomes = [classify(x, y) for x, y in zip(a, b)]
    wins = outcomes.count(1)
    return {"a_wins": wins, "b_wins": outcomes.count(-1), "ties": outcomes.count(0), "a_win_probability": wins / len(a), "a_win_wilson_95": wilson(wins, len(a))}
