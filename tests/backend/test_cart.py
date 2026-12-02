"""
Tests for the reorder cart quote endpoint (AG-101 Part A).
"""
import pytest


QUOTE_URL = "/api/cart/quote"


def _decimals(value: float) -> int:
    """Return the number of decimal places in a float's shortest repr."""
    text = repr(value)
    return len(text.split(".")[1]) if "." in text else 0


class TestCartQuoteEndpoint:
    """Test suite for POST /api/cart/quote."""

    def test_happy_path_matches_contract(self, client):
        """PCB-001 x 300 returns the exact contract body."""
        response = client.post(QUOTE_URL, json={"lines": [{"sku": "PCB-001", "qty": 300}]})
        assert response.status_code == 200
        assert response.json() == {
            "lines": [
                {
                    "sku": "PCB-001",
                    "name": "Single Layer PCB Assembly",
                    "qty": 300,
                    "unit_cost": 24.99,
                    "line_total": 7497.0,
                }
            ],
            "item_count": 1,
            "subtotal": 7497.0,
            "discount": 0.0,
            "total": 7497.0,
        }

    def test_multi_line_keeps_request_order(self, client):
        """Lines come back in request order; item_count is the line count."""
        request_lines = [
            {"sku": "TMP-201", "qty": 5},
            {"sku": "PCB-001", "qty": 100},
            {"sku": "HMD-202", "qty": 2},
        ]
        response = client.post(QUOTE_URL, json={"lines": request_lines})
        assert response.status_code == 200

        data = response.json()
        assert [line["sku"] for line in data["lines"]] == ["TMP-201", "PCB-001", "HMD-202"]
        assert [line["qty"] for line in data["lines"]] == [5, 100, 2]
        assert data["item_count"] == 3
        assert data["subtotal"] == round(sum(line["line_total"] for line in data["lines"]), 2)

    @pytest.mark.parametrize(
        "qty, subtotal, discount, total",
        [
            (79, 9875.0, 0.0, 9875.0),
            (80, 10000.0, 500.0, 9500.0),
            (81, 10125.0, 506.25, 9618.75),
        ],
    )
    def test_discount_threshold(self, client, qty, subtotal, discount, total):
        """HMD-202 ($125.00) crosses the $10,000 discount threshold at qty 80."""
        response = client.post(QUOTE_URL, json={"lines": [{"sku": "HMD-202", "qty": qty}]})
        assert response.status_code == 200

        data = response.json()
        assert data["lines"][0]["unit_cost"] == 125.0
        assert data["subtotal"] == subtotal
        assert data["discount"] == discount
        assert data["total"] == total

    def test_multi_line_cart_totaling_exactly_threshold_gets_discount(self, client):
        """Regression: several lines summing to exactly $10,000.00 earn the 5% discount.

        The threshold is on the cart subtotal, not on any single line, and the
        comparison is inclusive.
        """
        response = client.post(
            QUOTE_URL,
            json={"lines": [
                {"sku": "HMD-202", "qty": 40},  # 40 x 125.00 = 5000.00
                {"sku": "SRV-302", "qty": 4},   # 4 x 725.00  = 2900.00
                {"sku": "STP-303", "qty": 6},   # 6 x 325.00  = 1950.00
                {"sku": "SPR-601", "qty": 8},   # 8 x 18.75   = 150.00
            ]},
        )
        assert response.status_code == 200

        data = response.json()
        assert [line["line_total"] for line in data["lines"]] == [5000.0, 2900.0, 1950.0, 150.0]
        assert data["item_count"] == 4
        assert data["subtotal"] == 10000.0
        assert data["discount"] == 500.0
        assert data["total"] == 9500.0

    def test_money_rounded_to_two_decimals(self, client):
        """subtotal, discount and total have at most 2 decimal places."""
        response = client.post(QUOTE_URL, json={"lines": [{"sku": "TMP-201", "qty": 175}]})
        assert response.status_code == 200

        data = response.json()
        assert data["subtotal"] == 15662.5
        assert data["discount"] == 783.12
        assert data["total"] == 14879.38
        for field in ("subtotal", "discount", "total"):
            assert _decimals(data[field]) <= 2
        assert _decimals(data["lines"][0]["line_total"]) <= 2

    def test_unknown_sku_returns_404(self, client):
        """The first unknown SKU in request order is named in detail."""
        response = client.post(
            QUOTE_URL,
            json={"lines": [
                {"sku": "PCB-001", "qty": 1},
                {"sku": "XYZ-999", "qty": 1},
                {"sku": "ABC-000", "qty": 1},
            ]},
        )
        assert response.status_code == 404
        assert "XYZ-999" in response.json()["detail"]

    @pytest.mark.parametrize(
        "line",
        [
            {"sku": "PCB-001", "qty": 0},
            {"sku": "PCB-001", "qty": -1},
            {"sku": "PCB-001", "qty": 3.5},
            {"sku": "PCB-001", "qty": "300"},
            {"sku": "PCB-001", "qty": True},
            {"sku": "PCB-001"},
            {"sku": "PCB-001", "qty": 1_000_001},
            {"sku": "PCB-001", "qty": 10**307},
            {"sku": "PCB-001", "qty": 10**309},
        ],
    )
    def test_invalid_qty_returns_422(self, client, line):
        """qty must be a strict positive integer."""
        response = client.post(QUOTE_URL, json={"lines": [line]})
        assert response.status_code == 422
        assert isinstance(response.json()["detail"], list)

    def test_max_qty_is_accepted(self, client):
        """The largest allowed qty prices normally with finite totals."""
        response = client.post(
            QUOTE_URL, json={"lines": [{"sku": "HMD-202", "qty": 1_000_000}]}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["subtotal"] == 125_000_000.0
        assert data["total"] == 118_750_000.0

    @pytest.mark.parametrize("body", [{"lines": []}, {}])
    def test_empty_or_missing_lines_returns_422(self, client, body):
        """An empty or missing lines list is rejected."""
        response = client.post(QUOTE_URL, json=body)
        assert response.status_code == 422

    def test_duplicate_sku_returns_422(self, client):
        """The same SKU twice is rejected and the error names it."""
        response = client.post(
            QUOTE_URL,
            json={"lines": [
                {"sku": "PCB-001", "qty": 1},
                {"sku": "PCB-001", "qty": 2},
            ]},
        )
        assert response.status_code == 422
        assert "PCB-001" in str(response.json()["detail"])

    def test_quote_does_not_mutate_inventory(self, client):
        """A quote leaves GET /api/inventory unchanged."""
        before = client.get("/api/inventory").json()
        response = client.post(
            QUOTE_URL,
            json={"lines": [{"sku": "PCB-001", "qty": 300}, {"sku": "HMD-202", "qty": 80}]},
        )
        assert response.status_code == 200
        after = client.get("/api/inventory").json()
        assert after == before
