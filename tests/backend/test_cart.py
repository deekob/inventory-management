"""
Tests for the reorder cart quote API endpoint (AG-101).
"""
import pytest

QUOTE_URL = "/api/cart/quote"


def quote(client, lines):
    """Post a cart quote request with the given lines."""
    return client.post(QUOTE_URL, json={"lines": lines})


def assert_two_dp(value):
    """Assert a money value has at most two decimal places."""
    assert isinstance(value, (int, float))
    assert round(value, 2) == value


class TestCartQuoteEndpoints:
    """Test suite for POST /api/cart/quote."""

    def test_quote_single_line_matches_contract(self, client):
        """Test PCB-001 x 300 matches the contract example exactly."""
        response = quote(client, [{"sku": "PCB-001", "qty": 300}])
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

    def test_quote_multiple_lines_keep_order(self, client):
        """Test lines come back in request order with a line-based count."""
        request_lines = [
            {"sku": "TMP-201", "qty": 3},
            {"sku": "MCU-402", "qty": 10},
            {"sku": "PCB-001", "qty": 1},
        ]
        response = quote(client, request_lines)
        assert response.status_code == 200

        data = response.json()
        assert [line["sku"] for line in data["lines"]] == [
            "TMP-201", "MCU-402", "PCB-001"
        ]
        assert [line["qty"] for line in data["lines"]] == [3, 10, 1]
        # item_count is the number of lines, not the sum of quantities.
        assert data["item_count"] == 3

        expected_subtotal = round(89.5 * 3 + 6.5 * 10 + 24.99, 2)
        assert data["subtotal"] == expected_subtotal
        assert data["discount"] == 0.0
        assert data["total"] == expected_subtotal

    def test_quote_duplicate_skus_priced_separately(self, client):
        """Test duplicate SKUs are not merged by the backend."""
        response = quote(client, [
            {"sku": "PCB-001", "qty": 1},
            {"sku": "PCB-001", "qty": 2},
        ])
        assert response.status_code == 200

        data = response.json()
        assert data["item_count"] == 2
        assert [line["line_total"] for line in data["lines"]] == [
            24.99, 49.98
        ]

    def test_quote_line_structure(self, client):
        """Test each quote line has the contract fields and types."""
        response = quote(client, [{"sku": "SRV-302", "qty": 2}])
        assert response.status_code == 200

        line = response.json()["lines"][0]
        assert set(line) == {"sku", "name", "qty", "unit_cost", "line_total"}
        assert isinstance(line["name"], str)
        assert isinstance(line["qty"], int)
        assert isinstance(line["unit_cost"], (int, float))
        assert isinstance(line["line_total"], (int, float))

    def test_quote_below_discount_threshold(self, client):
        """Test a subtotal just below $10,000 gets no discount."""
        # SRV-302 is 725.00, so 13 units is 9425.00.
        response = quote(client, [{"sku": "SRV-302", "qty": 13}])
        assert response.status_code == 200

        data = response.json()
        assert data["subtotal"] == 9425.0
        assert data["discount"] == 0.0
        assert data["total"] == 9425.0

    def test_quote_at_exact_discount_threshold(self, client):
        """Test a subtotal of exactly $10,000.00 gets the 5% discount."""
        # HMD-202 is 125.00, so 80 units is exactly 10000.00.
        response = quote(client, [{"sku": "HMD-202", "qty": 80}])
        assert response.status_code == 200

        data = response.json()
        assert data["subtotal"] == 10000.0
        assert data["discount"] == 500.0
        assert data["total"] == 9500.0

    def test_quote_above_discount_threshold(self, client):
        """Test SRV-302 x 14 = 10150.00 gets a 507.50 discount."""
        response = quote(client, [{"sku": "SRV-302", "qty": 14}])
        assert response.status_code == 200

        data = response.json()
        assert data["subtotal"] == 10150.0
        assert data["discount"] == 507.5
        assert data["total"] == 9642.5

    def test_quote_padding_guard_blocks_discount(self, client):
        """Test a padded cart over $10,000 with average line < $50 gets 0."""
        # 10000.00 + 230 x 6.50 = 11495.00 over 231 lines (avg ~49.76).
        lines = [{"sku": "HMD-202", "qty": 80}]
        lines += [{"sku": "MCU-402", "qty": 1}] * 230
        response = quote(client, lines)
        assert response.status_code == 200

        data = response.json()
        assert data["item_count"] == 231
        assert data["subtotal"] == 11495.0
        assert data["subtotal"] / data["item_count"] < 50
        assert data["discount"] == 0.0
        assert data["total"] == 11495.0

    def test_quote_money_values_rounded(self, client):
        """Test all money values are rounded to 2 decimal places."""
        # Expected values worked out by hand, independent of the code path:
        # 15.99 x 7 = 111.93, 18.99 x 333 = 6323.67, 725.00 x 14 = 10150.00,
        # subtotal 16585.60, 5% discount 829.28, total 15756.32.
        response = quote(client, [
            {"sku": "ULS-205", "qty": 7},
            {"sku": "PSU-501", "qty": 333},
            {"sku": "SRV-302", "qty": 14},
        ])
        assert response.status_code == 200

        data = response.json()
        assert [line["line_total"] for line in data["lines"]] == [
            111.93, 6323.67, 10150.0
        ]
        assert data["subtotal"] == 16585.6
        assert data["discount"] == 829.28
        assert data["total"] == 15756.32
        for line in data["lines"]:
            assert_two_dp(line["unit_cost"])
            assert_two_dp(line["line_total"])
        for field in ("subtotal", "discount", "total"):
            assert_two_dp(data[field])

    def test_quote_unknown_sku(self, client):
        """Test an unknown SKU returns 404 naming the SKU."""
        response = quote(client, [{"sku": "NOPE-999", "qty": 1}])
        assert response.status_code == 404
        assert response.json()["detail"] == "Unknown SKU: NOPE-999"

    def test_quote_sku_lookup_is_case_sensitive(self, client):
        """Test SKU matching is exact and case-sensitive."""
        response = quote(client, [{"sku": "pcb-001", "qty": 1}])
        assert response.status_code == 404
        assert "pcb-001" in response.json()["detail"]

    def test_quote_mixed_known_and_unknown_skus(self, client):
        """Test a mix of SKUs returns 404 naming the first unknown one."""
        response = quote(client, [
            {"sku": "PCB-001", "qty": 1},
            {"sku": "BAD-001", "qty": 1},
            {"sku": "BAD-002", "qty": 1},
        ])
        assert response.status_code == 404
        assert response.json()["detail"] == "Unknown SKU: BAD-001"

    def test_quote_shape_validated_before_sku_lookup(self, client):
        """Test a 422 shape error wins over an unknown SKU."""
        response = quote(client, [
            {"sku": "BAD-001", "qty": 1},
            {"sku": "PCB-001", "qty": 0},
        ])
        assert response.status_code == 422

    @pytest.mark.parametrize("qty", [0, -1, 1.5, "3", True, None])
    def test_quote_invalid_qty(self, client, qty):
        """Test invalid quantities are rejected with 422."""
        response = quote(client, [{"sku": "PCB-001", "qty": qty}])
        assert response.status_code == 422

    def test_quote_missing_qty(self, client):
        """Test a line without qty is rejected with 422."""
        response = quote(client, [{"sku": "PCB-001"}])
        assert response.status_code == 422

    def test_quote_empty_lines(self, client):
        """Test an empty lines array is rejected with 422."""
        response = quote(client, [])
        assert response.status_code == 422

    def test_quote_missing_lines(self, client):
        """Test a body without lines is rejected with 422."""
        response = client.post(QUOTE_URL, json={})
        assert response.status_code == 422

    def test_quote_null_lines(self, client):
        """Test lines set to null is rejected with 422."""
        response = client.post(QUOTE_URL, json={"lines": None})
        assert response.status_code == 422

    def test_quote_non_string_sku(self, client):
        """Test a numeric SKU is rejected with 422."""
        response = quote(client, [{"sku": 1, "qty": 1}])
        assert response.status_code == 422


class TestCartQuoteQtyLimits:
    """Regression tests for oversized and non-finite quantities (AG-101 review)."""

    def test_quote_max_qty_accepted(self, client):
        """Test the largest allowed qty (1,000,000) is priced normally."""
        response = quote(client, [{"sku": "PCB-001", "qty": 1_000_000}])
        assert response.status_code == 200

        data = response.json()
        assert data["lines"][0]["line_total"] == 24990000.0
        assert data["total"] == 23740500.0

    @pytest.mark.parametrize("qty", [1_000_001, 10**306, 10**400])
    def test_quote_oversized_qty_rejected(self, client, qty):
        """Test quantities above 1,000,000 return 422, not 500 or null totals."""
        response = quote(client, [{"sku": "PCB-001", "qty": qty}])
        assert response.status_code == 422

    @pytest.mark.parametrize("raw_qty", ["NaN", "Infinity", "-Infinity", "1e400"])
    def test_quote_non_finite_qty_rejected(self, client, raw_qty):
        """Test NaN and infinite quantities return a JSON 422, not 500."""
        body = '{"lines": [{"sku": "PCB-001", "qty": %s}]}' % raw_qty
        response = client.post(
            QUOTE_URL,
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422
        assert "detail" in response.json()

    def test_quote_oversized_qty_on_later_line_rejected(self, client):
        """Test one oversized line rejects the whole request, wherever it is."""
        response = quote(client, [
            {"sku": "PCB-001", "qty": 1},
            {"sku": "MCU-402", "qty": 10**400},
        ])
        assert response.status_code == 422

    def test_quote_oversized_qty_wins_over_unknown_sku(self, client):
        """Test the 422 shape check runs before the 404 SKU lookup."""
        response = quote(client, [
            {"sku": "NOPE-999", "qty": 1},
            {"sku": "PCB-001", "qty": 1_000_001},
        ])
        assert response.status_code == 422

    def test_quote_non_finite_qty_on_later_line_rejected(self, client):
        """Test NaN on a later line is a 422 and not a 500 or 404."""
        body = (
            '{"lines": [{"sku": "NOPE-999", "qty": 1},'
            ' {"sku": "PCB-001", "qty": NaN}]}'
        )
        response = client.post(
            QUOTE_URL,
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422

    def test_quote_float_spelling_of_max_qty_rejected(self, client):
        """Test qty stays a strict integer even at the cap (1e6 is a float)."""
        response = client.post(
            QUOTE_URL,
            content='{"lines": [{"sku": "PCB-001", "qty": 1e6}]}',
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422

    def test_quote_multiple_max_qty_lines_stay_finite(self, client):
        """Test several max-qty lines give finite totals, never null."""
        response = quote(client, [
            {"sku": "PCB-001", "qty": 1_000_000},
            {"sku": "SRV-302", "qty": 1_000_000},
        ])
        assert response.status_code == 200

        data = response.json()
        # 24.99 x 1e6 + 725.00 x 1e6 = 749,990,000.00; 5% discount applies.
        assert data["subtotal"] == 749990000.0
        assert data["discount"] == 37499500.0
        assert data["total"] == 712490500.0
        for field in ("subtotal", "discount", "total"):
            assert isinstance(data[field], (int, float))
