"""Tests for the shared pricing helpers in server/pricing.py."""
import pytest

from pricing import bulk_discount, line_total, subtotal


class TestLineTotal:
    def test_multiplies_and_rounds(self):
        assert line_total(24.99, 3) == 74.97

    def test_rounds_to_cents(self):
        assert line_total(0.333, 3) == 1.0


class TestSubtotal:
    def test_sums_lines(self):
        assert subtotal([100.0, 250.5]) == 350.5


class TestBulkDiscount:
    def test_no_discount_below_threshold(self):
        assert bulk_discount([9_999.99]) == 0.0

    def test_discount_at_threshold(self):
        assert bulk_discount([10_000.00]) == pytest.approx(500.0)

    def test_discount_above_threshold(self):
        assert bulk_discount([6_000.0, 6_000.0]) == pytest.approx(600.0)

    def test_no_discount_when_padded_with_tiny_lines(self):
        lines = [10.0] * 1_000 + [1.0]
        assert bulk_discount(lines) == 0.0
