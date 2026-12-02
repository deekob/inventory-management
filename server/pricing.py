"""Shared pricing helpers for purchasing quotes and purchase orders."""

BULK_DISCOUNT_THRESHOLD = 10_000.00
BULK_DISCOUNT_RATE = 0.05
# Stops a cart being padded with many tiny lines just to cross the threshold.
MIN_AVERAGE_LINE_VALUE = 50.00


def line_total(unit_cost: float, qty: int) -> float:
    """Return the extended cost of a single line, rounded to cents."""
    return round(unit_cost * qty, 2)


def subtotal(line_totals: list[float]) -> float:
    """Return the sum of line totals, rounded to cents."""
    return round(sum(line_totals), 2)


def bulk_discount(line_totals: list[float]) -> float:
    """Return the bulk discount for a set of line totals.

    5% off when the subtotal is $10,000 or more, provided the average
    line value is at least $50.
    """
    amount = subtotal(line_totals)
    average_line = amount / len(line_totals)
    if amount >= BULK_DISCOUNT_THRESHOLD and average_line >= MIN_AVERAGE_LINE_VALUE:
        return round(amount * BULK_DISCOUNT_RATE, 2)
    return 0.0
