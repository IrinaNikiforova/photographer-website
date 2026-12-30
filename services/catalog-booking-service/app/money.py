"""Money rules (REQ-003 BR-12, AC-10, AC-15, AC-19).

A CAD amount is stored as an integer count of ten-thousandths of a dollar ("units"). No float is used anywhere.
The tax helper below is not part of any response: the contract says the 13% tax is not shown until OQ-087 is
answered. It exists so the rounding rule can be tested, and it is not wired into any endpoint.
"""

from __future__ import annotations

import re
from typing import Final

UNITS_PER_DOLLAR: Final = 10_000
MAX_MONEY_UNITS: Final = 2**63 - 1
MAX_PERCENT: Final = 100
HST_PERCENT: Final = 13
PERCENT_KIND: Final = "PERCENT"
FIXED_KIND: Final = "FIXED"

_MONEY_PATTERN: Final = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]{1,4})?")
_PERCENT_PATTERN: Final = re.compile(r"0|[1-9][0-9]{0,2}")


def parse_money(text: str) -> int | None:
    """Units for a decimal string with up to 4 decimals, no sign and no leading zeros. None when refused."""
    if _MONEY_PATTERN.fullmatch(text) is None:
        return None
    whole, _, fraction = text.partition(".")
    units = int(whole) * UNITS_PER_DOLLAR + int(fraction.ljust(4, "0"))
    if units > MAX_MONEY_UNITS:
        return None
    return units


def format_money(units: int) -> str:
    """Canonical decimal string: no trailing zeros, no decimal point when the amount is whole."""
    whole, fraction = divmod(units, UNITS_PER_DOLLAR)
    if fraction == 0:
        return str(whole)
    return f"{whole}.{fraction:04d}".rstrip("0")


def parse_percent(text: str) -> int | None:
    """A whole percentage from 0 to 100 inclusive, as text. None when refused (AC-15)."""
    if _PERCENT_PATTERN.fullmatch(text) is None:
        return None
    value = int(text)
    return value if value <= MAX_PERCENT else None


def hst_cents(price_units: int) -> int:
    """HST (13%) on a price, in whole cents, rounded half up to the cent. Not exposed in any response."""
    if price_units < 0:
        raise ValueError("price must not be negative")
    # 13% of (units / 10 000) dollars, expressed in cents: units * 13 / 10 000.
    quotient, remainder = divmod(price_units * HST_PERCENT, UNITS_PER_DOLLAR)
    if 2 * remainder >= UNITS_PER_DOLLAR:
        quotient += 1
    return quotient


def discounted_price_units(price_units: int, kind: str, value: int) -> int:
    """The price after a discount, in units. Never below zero (BR-12, Q12).

    PERCENT: value is a whole percentage 0 to 100; the discount is rounded half up to the nearest unit.
    FIXED: value is the amount deducted, in units.
    """
    if kind == PERCENT_KIND:
        quotient, remainder = divmod(price_units * value, MAX_PERCENT)
        if 2 * remainder >= MAX_PERCENT:
            quotient += 1
        return max(price_units - quotient, 0)
    if kind == FIXED_KIND:
        return max(price_units - value, 0)
    raise ValueError(f"unknown discount kind: {kind}")
