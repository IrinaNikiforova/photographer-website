"""Keyset paging for the photo lists (photo-service design 4.2; REQ-002 BR-15, BR-16, BR-17).

The page size is fixed at 10 (no limit parameter). The cursor is an opaque URL-safe string that encodes the
(uploadedAt, id) of the last item of a page, so uploads made after a page was read do not shift it.
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from typing import Final

from app.errors import ApiError, DetailCode, FieldError, validation_failed
from app.util import TIMESTAMP_PATTERN, canonical_uuid

PAGE_SIZE: Final = 10
MAX_CURSOR_CHARS: Final = 200


@dataclass(frozen=True)
class Cursor:
    uploaded_at: str
    item_id: str


def encode_cursor(cursor: Cursor) -> str:
    raw = f"{cursor.uploaded_at}|{cursor.item_id}".encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(text: str | None) -> Cursor | None:
    """None when no cursor is sent. Raises 400 VALIDATION_FAILED on field cursor for anything malformed."""
    if text is None:
        return None
    if not text or len(text) > MAX_CURSOR_CHARS:
        raise _invalid_cursor()
    try:
        padded = text + "=" * (-len(text) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        raise _invalid_cursor() from None
    parts = decoded.split("|")
    if len(parts) != 2:
        raise _invalid_cursor()
    uploaded_at, item_id = parts
    if TIMESTAMP_PATTERN.fullmatch(uploaded_at) is None:
        raise _invalid_cursor()
    canonical = canonical_uuid(item_id)
    if canonical is None:
        raise _invalid_cursor()
    return Cursor(uploaded_at=uploaded_at, item_id=canonical)


def _invalid_cursor() -> ApiError:
    return validation_failed([FieldError("cursor", DetailCode.INVALID, "The cursor is not valid.")])
