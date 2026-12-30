"""Unit tests for money parsing, cents, HST rounding and discount rules (REQ-003 BR-12; AC-10, AC-15, AC-19)."""

from __future__ import annotations

import pytest

from app.money import (
    FIXED_KIND,
    MAX_MONEY_UNITS,
    PERCENT_KIND,
    discounted_price_units,
    format_money,
    hst_cents,
    parse_money,
    parse_percent,
)


@pytest.mark.ac("AC-19", "BR-12")
@pytest.mark.parametrize(
    ("text", "units"),
    [("10.1234", 101_234), ("0", 0), ("0.5", 5_000), ("100", 1_000_000), ("0.0001", 1)],
)
def test_parse_money_accepts_up_to_four_decimals(text: str, units: int) -> None:
    assert parse_money(text) == units


@pytest.mark.ac("AC-19", "BR-12")
@pytest.mark.parametrize("text", ["10.12345", "-0.01", ".5", "10.", "01", "1e3", " 1", "1,00", "+1"])
def test_parse_money_refuses_bad_text(text: str) -> None:
    assert parse_money(text) is None


def test_parse_money_refuses_values_beyond_storage() -> None:
    assert parse_money("922337203685477.5807") == MAX_MONEY_UNITS
    assert parse_money("922337203685477.5808") is None


def test_format_money_is_canonical() -> None:
    assert format_money(101_234) == "10.1234"
    assert format_money(100_000) == "10"
    assert format_money(5_000) == "0.5"
    assert format_money(1) == "0.0001"
    assert format_money(0) == "0"


@pytest.mark.ac("AC-15")
@pytest.mark.parametrize(("text", "value"), [("0", 0), ("100", 100), ("15", 15)])
def test_parse_percent_accepts_zero_to_hundred(text: str, value: int) -> None:
    assert parse_percent(text) == value


@pytest.mark.ac("AC-15")
@pytest.mark.parametrize("text", ["101", "-1", "007", "1.5", "", "100.0"])
def test_parse_percent_refuses_outside_range_and_bad_text(text: str) -> None:
    assert parse_percent(text) is None


@pytest.mark.parametrize(
    ("price_units", "cents"),
    [
        (0, 0),  # 0.00 -> 0.00
        (100_000, 130),  # 10.00 -> 1.30
        (101_234, 132),  # 10.1234 -> HST 1.316042 -> 1.32
        (1, 0),  # 0.0001 -> 0.0013 cents -> 0
        (5_000, 7),  # 0.50 -> 0.065 dollars = 6.5 cents, half up -> 7
        (4_999, 6),  # 0.4999 -> 6.4987 cents -> 6
    ],
)
def test_hst_is_rounded_half_up_to_the_cent(price_units: int, cents: int) -> None:
    assert hst_cents(price_units) == cents


def test_hst_refuses_negative_price() -> None:
    with pytest.raises(ValueError, match="negative"):
        hst_cents(-1)


@pytest.mark.ac("AC-10", "AC-15")
def test_percent_discount_is_rounded_half_up_to_one_unit() -> None:
    assert discounted_price_units(100_000, PERCENT_KIND, 15) == 85_000
    assert discounted_price_units(1, PERCENT_KIND, 50) == 0  # 0.5 unit rounds up to 1
    assert discounted_price_units(1, PERCENT_KIND, 49) == 1  # 0.49 unit rounds down to 0


@pytest.mark.ac("AC-15")
def test_percent_discount_bounds_keep_the_price() -> None:
    assert discounted_price_units(100_000, PERCENT_KIND, 0) == 100_000
    assert discounted_price_units(100_000, PERCENT_KIND, 100) == 0


@pytest.mark.ac("AC-10")
def test_fixed_discount_is_deducted_and_never_goes_below_zero() -> None:
    assert discounted_price_units(100_000, FIXED_KIND, 30_000) == 70_000
    assert discounted_price_units(100_000, FIXED_KIND, 100_000) == 0  # equal to the price: result 0
    assert discounted_price_units(100, FIXED_KIND, 500) == 0  # would be negative: clamped to 0


def test_unknown_discount_kind_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown discount kind"):
        discounted_price_units(100, "HALF", 1)
