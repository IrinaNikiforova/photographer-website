"""Metadata removal from PNG files (photo-service design 5.7, owner decision 2026-12-01).

Byte-level: each kept chunk is copied with its length, type, data and CRC. Kept: IHDR, PLTE, IDAT, IEND (structure and
pixels), tRNS (transparency) and the colour chunks gAMA, cHRM, sRGB, iCCP, sBIT. Every other chunk is dropped, including
text chunks, eXIf, tIME, pHYs, bKGD, hIST, sPLT and private ancillary chunks.

A damaged file raises DamagedFileError: a bad CRC, a truncated chunk, a missing IHDR (first chunk) or IEND, no IDAT,
an unknown critical chunk, or bytes after IEND.
"""

from __future__ import annotations

import zlib
from typing import Final

from app.errors import DamagedFileError

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
_MAX_CHUNK_LENGTH: Final = 2**31 - 1
_IHDR: Final = b"IHDR"
_IDAT: Final = b"IDAT"
_IEND: Final = b"IEND"
_KNOWN_CRITICAL: Final = frozenset({b"IHDR", b"PLTE", _IDAT, _IEND})
_KEPT: Final = frozenset(
    {
        b"IHDR",
        b"PLTE",
        _IDAT,
        _IEND,
        b"tRNS",
        b"gAMA",
        b"cHRM",
        b"sRGB",
        b"iCCP",
        b"sBIT",
    }
)
_IHDR_LENGTH: Final = 13


def strip_png(data: bytes) -> bytes:
    """Return the PNG bytes without metadata chunks. Raises DamagedFileError if the file is damaged."""
    if not data.startswith(PNG_SIGNATURE):
        raise DamagedFileError("missing PNG signature")
    out = bytearray(PNG_SIGNATURE)
    pos = len(PNG_SIGNATURE)
    seen_header = False
    seen_data = False
    first = True
    while True:
        length, ctype, end = _read_chunk_header(data, pos)
        body = data[pos + 8 : pos + 8 + length]
        expected_crc = int.from_bytes(data[pos + 8 + length : end], "big")
        if zlib.crc32(ctype + body) != expected_crc:
            raise DamagedFileError("chunk CRC does not match")
        if first and ctype != _IHDR:
            raise DamagedFileError("first chunk is not IHDR")
        first = False
        if ctype == _IHDR:
            if seen_header or length != _IHDR_LENGTH:
                raise DamagedFileError("invalid IHDR chunk")
            seen_header = True
        if ctype[0:1].isupper() and ctype not in _KNOWN_CRITICAL:
            raise DamagedFileError("unknown critical chunk")
        if ctype == _IDAT:
            seen_data = True
        if ctype == _IEND:
            if length != 0 or not seen_data:
                raise DamagedFileError("invalid IEND chunk or no image data")
            out += data[pos:end]
            pos = end
            break
        if ctype in _KEPT:
            out += data[pos:end]
        pos = end
    if pos != len(data):
        raise DamagedFileError("data after IEND")
    return bytes(out)


def _read_chunk_header(data: bytes, pos: int) -> tuple[int, bytes, int]:
    """Length, type and end position of the chunk at pos. Raises if the chunk runs past the file."""
    if pos + 8 > len(data):
        raise DamagedFileError("truncated chunk header or missing IEND")
    length = int.from_bytes(data[pos : pos + 4], "big")
    if length > _MAX_CHUNK_LENGTH:
        raise DamagedFileError("chunk length out of range")
    ctype = data[pos + 4 : pos + 8]
    if not ctype.isalpha():
        raise DamagedFileError("chunk type is not four ASCII letters")
    end = pos + 8 + length + 4
    if end > len(data):
        raise DamagedFileError("truncated chunk")
    return length, ctype, end
