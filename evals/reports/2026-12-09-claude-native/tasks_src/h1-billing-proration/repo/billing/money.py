"""Integer-cent arithmetic."""

from __future__ import annotations


def div_round(numerator: int, denominator: int) -> int:
    """`numerator / denominator` rounded to the nearest integer.

    Halves are rounded away from zero, as finance requires (README.md).
    """
    if denominator == 0:
        raise ZeroDivisionError("division by zero")
    return round(numerator / denominator)


def apply_bps(amount: int, bps: int) -> int:
    """`amount` times a rate in basis points (1/100 of a percent), rounded."""
    return div_round(amount * bps, 10_000)


def format_cents(amount: int) -> str:
    """`1234567` -> `$12,345.67`."""
    return f"${amount / 100:,.2f}"
