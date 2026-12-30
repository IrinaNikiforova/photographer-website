"""Decoding and checking of uploaded photo content (REQ-002 BR-11, BR-25, BR-26; ADR-0008 decisions 3, 4 and 7).

The client's content type and file name are never used. The format is detected from the magic bytes:
JPEG starts with FF D8 FF, PNG with the 8-byte PNG signature. Size is checked on the decoded bytes (10,000,000 bytes).
The encoded text is checked against the maximum encoded length before it is decoded.
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from app.errors import ApiError, DamagedFileError, DetailCode, ErrorCode, FieldError, unsupported_file
from app.jpeg import strip_jpeg
from app.png import PNG_SIGNATURE, strip_png

MAX_PHOTO_BYTES: Final = 10_000_000
# Base64 length of MAX_PHOTO_BYTES bytes: 4 * ceil(10,000,000 / 3). A longer text cannot decode to a valid file.
MAX_ENCODED_CHARS: Final = 4 * ((MAX_PHOTO_BYTES + 2) // 3)
JPEG_SIGNATURE: Final = b"\xff\xd8\xff"


class ContentType(StrEnum):
    JPEG = "image/jpeg"
    PNG = "image/png"


@dataclass(frozen=True)
class PreparedPhoto:
    """A decoded file after metadata removal.

    `content` is the stored file, with metadata removed. `uploaded_size` is the length of the file as uploaded, before
    metadata removal; it is the photo's sizeBytes (BR-11, owner decision OQ-151, 2026-12-15).
    """

    content: bytes
    content_type: ContentType
    uploaded_size: int


def prepare_photo(content_base64: str) -> PreparedPhoto:
    """Decode, check and clean an uploaded file. Raises ApiError 400 for a refused file; nothing is stored here.

    The 10,000,000-byte limit is checked on the uploaded bytes, before metadata removal (BR-11, AC-12, OQ-125), so a
    file over the limit is refused even if it would be within the limit after removal.
    """
    raw = decode_base64(content_base64)
    if len(raw) > MAX_PHOTO_BYTES:
        raise unsupported_file(DetailCode.FILE_TOO_LARGE, "The file must be at most 10,000,000 bytes.")
    try:
        if raw.startswith(JPEG_SIGNATURE):
            return PreparedPhoto(strip_jpeg(raw), ContentType.JPEG, len(raw))
        if raw.startswith(PNG_SIGNATURE):
            return PreparedPhoto(strip_png(raw), ContentType.PNG, len(raw))
    except DamagedFileError:
        raise unsupported_file(
            DetailCode.UNSUPPORTED_FILE_FORMAT, "The file is damaged or not a readable JPEG or PNG file."
        ) from None
    raise unsupported_file(DetailCode.UNSUPPORTED_FILE_FORMAT, "The file must be a JPEG or PNG file.")


def decode_base64(content_base64: str) -> bytes:
    """Strict standard base64 (no whitespace, correct padding). The length is checked before decoding."""
    if len(content_base64) > MAX_ENCODED_CHARS:
        raise unsupported_file(DetailCode.FILE_TOO_LARGE, "The file must be at most 10,000,000 bytes.")
    try:
        return base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(
            400,
            ErrorCode.VALIDATION_FAILED,
            "The request is not valid.",
            [FieldError("contentBase64", DetailCode.INVALID, "The content must be standard base64 text.")],
        ) from None
