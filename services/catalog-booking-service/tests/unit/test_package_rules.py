"""Unit tests for package field rules: text, duration, people range and discount (REQ-003 BR-2 to BR-5)."""

from __future__ import annotations

from typing import Any

import pytest

from app.errors import ApiError
from app.package_input import create_values


def _body(**overrides: Any) -> dict[str, object]:
    body: dict[str, object] = {
        "name": "Yoga session",
        "description": "A calm outdoor session.",
        "priceCad": "100",
        "durationHours": 1,
        "durationMinutes": 0,
    }
    body.update(overrides)
    return body


def _refused_fields(body: dict[str, object]) -> list[tuple[str, str]]:
    with pytest.raises(ApiError) as caught:
        create_values(body)
    assert caught.value.status == 400
    return [(item.field, str(item.code)) for item in caught.value.details]


@pytest.mark.ac("AC-17")
@pytest.mark.parametrize(
    ("hours", "minutes", "total"),
    [(1, 0, 60), (0, 1, 1), (0, 59, 59), (0, 30, 30)],
)
def test_duration_between_one_and_sixty_minutes_is_accepted(hours: int, minutes: int, total: int) -> None:
    values = create_values(_body(durationHours=hours, durationMinutes=minutes))
    assert values.duration_minutes == total


@pytest.mark.ac("AC-17")
@pytest.mark.parametrize(
    ("hours", "minutes", "field"),
    [(1, 1, "durationMinutes"), (0, 0, "durationMinutes"), (24, 0, "durationHours"), (0, 60, "durationMinutes")],
)
def test_duration_outside_one_to_sixty_minutes_is_refused(hours: int, minutes: int, field: str) -> None:
    assert (field, "INVALID") in _refused_fields(_body(durationHours=hours, durationMinutes=minutes))


@pytest.mark.ac("AC-2")
def test_name_of_exactly_128_characters_is_accepted_and_129_refused() -> None:
    assert len(create_values(_body(name="N" * 128)).name) == 128
    assert ("name", "TOO_LONG") in _refused_fields(_body(name="N" * 129))


@pytest.mark.ac("AC-2")
def test_name_counts_unicode_characters_not_bytes() -> None:
    emoji_name = "\U0001f600" * 128  # 128 code points, 512 UTF-8 bytes
    assert create_values(_body(name=emoji_name)).name == emoji_name


@pytest.mark.ac("AC-13")
def test_name_is_trimmed_before_the_length_check() -> None:
    assert create_values(_body(name="  " + "N" * 128 + "  ")).name == "N" * 128


@pytest.mark.ac("AC-33")
@pytest.mark.parametrize("name", ["", "   ", "\t \n"])
def test_name_that_is_only_whitespace_is_refused(name: str) -> None:
    assert ("name", "TOO_SHORT") in _refused_fields(_body(name=name))


@pytest.mark.ac("AC-3")
def test_description_of_exactly_500_characters_is_accepted_and_501_refused() -> None:
    assert len(create_values(_body(description="D" * 500)).description) == 500
    assert ("description", "TOO_LONG") in _refused_fields(_body(description="D" * 501))


@pytest.mark.ac("AC-32")
@pytest.mark.parametrize("text", ["first\nsecond", "first\rsecond", "first\u2028second", "first\x0bsecond"])
def test_description_with_a_line_break_is_refused(text: str) -> None:
    assert ("description", "INVALID") in _refused_fields(_body(description=text))


@pytest.mark.ac("AC-4")
@pytest.mark.parametrize("field", ["name", "description", "priceCad", "durationHours", "durationMinutes"])
def test_each_required_field_is_refused_when_missing(field: str) -> None:
    body = _body()
    del body[field]
    assert (field, "REQUIRED") in _refused_fields(body)


@pytest.mark.ac("AC-18")
def test_non_integer_people_count_is_refused() -> None:
    assert ("peopleMin", "INVALID") in _refused_fields(_body(peopleMin=2.5, peopleMax=4))


@pytest.mark.ac("AC-14")
def test_people_range_needs_both_bounds_or_neither() -> None:
    assert ("peopleMax", "REQUIRED") in _refused_fields(_body(peopleMin=2))
    assert create_values(_body()).people_min is None


@pytest.mark.ac("AC-15")
@pytest.mark.parametrize(("value", "accepted"), [("0", True), ("100", True), ("101", False), ("-1", False)])
def test_percent_discount_range(value: str, accepted: bool) -> None:
    body = _body(discount={"type": "PERCENT", "value": value})
    if accepted:
        assert create_values(body).discount is not None
    else:
        assert ("discount.value", "INVALID") in _refused_fields(body)


@pytest.mark.ac("AC-10")
def test_fixed_discount_equal_to_price_is_accepted_and_greater_is_refused() -> None:
    assert create_values(_body(priceCad="10", discount={"type": "FIXED", "value": "10"})).discount is not None
    assert ("discount.value", "INVALID") in _refused_fields(
        _body(priceCad="10", discount={"type": "FIXED", "value": "10.0001"})
    )


@pytest.mark.ac("AC-19")
def test_price_zero_is_allowed_and_negative_price_is_refused() -> None:
    assert create_values(_body(priceCad="0")).price_units == 0
    assert ("priceCad", "INVALID") in _refused_fields(_body(priceCad="-0.01"))


def test_state_defaults_to_draft_and_only_two_values_are_allowed() -> None:
    assert create_values(_body()).state == "DRAFT"
    assert ("state", "INVALID") in _refused_fields(_body(state="ARCHIVED"))


def test_unknown_fields_are_ignored() -> None:
    values = create_values(_body(unknownField="x", accountStatus="BLOCKED"))
    assert values.name == "Yoga session"
