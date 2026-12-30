"""Unit tests for the keyset cursor and the page size (REQ-002 BR-15, BR-16, BR-17; AC-15)."""

from __future__ import annotations

import base64

import pytest

from app.errors import ApiError
from app.paging import MAX_CURSOR_CHARS, PAGE_SIZE, Cursor, decode_cursor, encode_cursor

ITEM_ID = "7c1d0c4e-2f3a-4b5c-8d9e-0f1a2b3c4d5e"
STAMP = "2026-12-10T12:00:00.000Z"


@pytest.mark.ac("BR-16")
def test_page_size_is_fixed_at_ten() -> None:
    assert PAGE_SIZE == 10


@pytest.mark.ac("AC-15")
def test_cursor_round_trips_the_position_of_the_last_item() -> None:
    cursor = Cursor(uploaded_at=STAMP, item_id=ITEM_ID)
    text = encode_cursor(cursor)
    assert "=" not in text
    assert "+" not in text and "/" not in text
    assert decode_cursor(text) == cursor


def test_absent_cursor_means_the_first_page() -> None:
    assert decode_cursor(None) is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not base64 !!",
        base64.urlsafe_b64encode(b"no-separator").decode("ascii"),
        base64.urlsafe_b64encode(f"{STAMP}|{ITEM_ID}|extra".encode("ascii")).decode("ascii"),
        base64.urlsafe_b64encode(f"yesterday|{ITEM_ID}".encode("ascii")).decode("ascii"),
        base64.urlsafe_b64encode(f"{STAMP}|not-a-uuid".encode("ascii")).decode("ascii"),
        base64.urlsafe_b64encode(b"\xff\xfe").decode("ascii"),
        "A" * (MAX_CURSOR_CHARS + 1),
    ],
    ids=[
        "empty",
        "not-base64",
        "no-separator",
        "too-many-parts",
        "bad-timestamp",
        "bad-id",
        "not-ascii",
        "too-long",
    ],
)
@pytest.mark.ac("AC-15")
def test_malformed_cursor_is_a_validation_error_on_cursor(text: str) -> None:
    with pytest.raises(ApiError) as caught:
        decode_cursor(text)
    assert caught.value.status == 400
    assert [(item.field, str(item.code)) for item in caught.value.details] == [("cursor", "INVALID")]
