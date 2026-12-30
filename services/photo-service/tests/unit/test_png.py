"""Unit tests for PNG metadata removal (design 5.7; REQ-002 BR-25, BR-26; AC-24, AC-25)."""

from __future__ import annotations

import struct

import pytest

from app.errors import DamagedFileError
from app.png import PNG_SIGNATURE, strip_png
from tests.images import (
    GAMA,
    IEND,
    IHDR,
    PNG_METADATA,
    build_png,
    chunk,
    chunk_types,
)


@pytest.mark.ac("AC-24", "BR-25")
def test_removes_text_exif_time_and_physical_size_chunks() -> None:
    stripped = strip_png(build_png(metadata=PNG_METADATA))
    assert stripped == build_png()
    assert chunk_types(stripped) == [b"IHDR", b"gAMA", b"IDAT", b"IEND"]


@pytest.mark.ac("AC-24", "BR-25")
def test_keeps_colour_and_image_chunks_byte_for_byte() -> None:
    stripped = strip_png(build_png(metadata=PNG_METADATA))
    assert IHDR in stripped
    assert GAMA in stripped
    assert stripped.startswith(PNG_SIGNATURE)


@pytest.mark.ac("AC-24", "BR-25")
def test_keeps_transparency_and_other_colour_chunks_listed_in_the_rule() -> None:
    kept = [
        chunk(b"tRNS", b"\x00\x00"),
        chunk(b"cHRM", struct.pack(">8I", *range(1, 9))),
        chunk(b"sRGB", b"\x00"),
        chunk(b"sBIT", b"\x08\x08\x08"),
        chunk(b"iCCP", b"profile\x00\x00" + b"zlib-bytes"),
    ]
    stripped = strip_png(build_png(metadata=kept))
    assert stripped == build_png(metadata=kept)


@pytest.mark.ac("AC-24", "BR-25")
def test_drops_private_and_unknown_ancillary_chunks() -> None:
    private = chunk(b"prVt", b"private-data")
    background = chunk(b"bKGD", b"\x00\x00\x00\x00\x00\x00")
    stripped = strip_png(build_png(metadata=[private, background]))
    assert stripped == build_png()


@pytest.mark.ac("AC-24")
def test_stored_file_is_never_larger_than_the_uploaded_file() -> None:
    uploaded = build_png(metadata=PNG_METADATA)
    assert len(strip_png(uploaded)) < len(uploaded)


@pytest.mark.ac("AC-25", "BR-26")
@pytest.mark.parametrize(
    "damaged",
    [
        pytest.param(build_png()[:-1] + bytes([build_png()[-1] ^ 1]), id="bad-crc-on-iend"),
        pytest.param(build_png()[:-6], id="truncated-iend"),
        pytest.param(PNG_SIGNATURE + IHDR + GAMA, id="missing-iend"),
        pytest.param(build_png() + b"trailing", id="data-after-iend"),
        pytest.param(PNG_SIGNATURE + chunk(b"gAMA", b"\x00\x00\x00\x01") + IHDR + IEND, id="ihdr-not-first"),
        pytest.param(PNG_SIGNATURE + IHDR + chunk(b"gAMA", b"\x00\x00\x00\x01") + IEND, id="no-image-data"),
        pytest.param(PNG_SIGNATURE + chunk(b"IHDR", b"\x00" * 12) + IEND, id="ihdr-wrong-length"),
        pytest.param(
            PNG_SIGNATURE + IHDR + chunk(b"XYZW", b"unknown-critical") + chunk(b"IDAT", b"") + IEND,
            id="unknown-critical",
        ),
        pytest.param(PNG_SIGNATURE + IHDR + chunk(b"IDAT", b"") + b"\x00\x00\x00\x00ab\x00\x00", id="non-letter-type"),
        pytest.param(b"\x89PNG\r\n\x1a\nnot-a-chunk", id="garbage-after-signature"),
    ],
)
def test_damaged_png_is_refused(damaged: bytes) -> None:
    with pytest.raises(DamagedFileError):
        strip_png(damaged)


@pytest.mark.ac("AC-25", "BR-26")
def test_bad_crc_on_a_dropped_chunk_is_refused() -> None:
    good_text = chunk(b"tEXt", b"Comment\x00hello")
    corrupted = good_text[:-1] + bytes([good_text[-1] ^ 0xFF])
    with pytest.raises(DamagedFileError, match="CRC"):
        strip_png(build_png(metadata=[corrupted]))
