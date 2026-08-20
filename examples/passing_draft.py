"""Compliant draft for the discrete verification demo."""


def score(values):
    """Sum positive even values with shallow control flow."""
    total = 0
    for value in values:
        if value > 0 and value % 2 == 0:
            total += value
    return total
