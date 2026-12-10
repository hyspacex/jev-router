"""Integer-cent arithmetic."""

from __future__ import annotations


def div_round(numerator: int, denominator: int) -> int:
    """`numerator / denominator` rounded to the nearest integer.

    Halves are rounded away from zero, as finance requires (README.md).
    """
    if denominator == 0:
        raise ZeroDivisionError("division by zero")
    if denominator < 0:
        numerator, denominator = -numerator, -denominator
    quotient, remainder = divmod(abs(numerator), denominator)
    if 2 * remainder >= denominator:
        quotient += 1
    return quotient if numerator >= 0 else -quotient


def apply_bps(amount: int, bps: int) -> int:
    """`amount` times a rate in basis points (1/100 of a percent), rounded."""
    return div_round(amount * bps, 10_000)


def format_cents(amount: int) -> str:
    """`1234567` -> `$12,345.67`; `-5` -> `-$0.05`."""
    sign = "-" if amount < 0 else ""
    dollars, cents = divmod(abs(amount), 100)
    return f"{sign}${dollars:,}.{cents:02d}"
