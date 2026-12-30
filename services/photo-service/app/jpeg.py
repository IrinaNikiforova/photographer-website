"""Metadata removal from JPEG files (photo-service design 5.7, owner decision Q13, 2026-12-01).

Byte-level: the image data is never re-encoded. The stored file keeps the start of image, the JFIF header (APP0),
the ICC colour profile (APP2), every other non-application segment (frame header, tables, restart interval) and the
scan data byte for byte, then the end of image. Application segments (APP1 to APP15, including EXIF, XMP, IPTC,
APP13 and APP14), comment segments and any other APP0 are dropped. Bytes after the end of image are dropped.

A file that cannot be parsed to its end raises DamagedFileError (the caller refuses it with 400).
"""

from __future__ import annotations

from typing import Final

from app.errors import DamagedFileError

_SOI: Final = 0xD8
_EOI: Final = 0xD9
_SOS: Final = 0xDA
_COM: Final = 0xFE
_TEM: Final = 0x01
_APP0: Final = 0xE0
_APP2: Final = 0xE2
_APP_FIRST: Final = 0xE0
_APP_LAST: Final = 0xEF
_JFIF_ID: Final = b"JFIF\x00"
_ICC_ID: Final = b"ICC_PROFILE\x00"
_RST_FIRST: Final = 0xD0
_RST_LAST: Final = 0xD7
# Start-of-frame markers: C0 to CF, except DHT (C4), JPG (C8) and DAC (CC).
_SOF_MARKERS: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
# Markers that carry a two-byte length: frame and table markers, DNL/DRI/DHP/EXP, SOS, application and comment.
_LENGTH_MARKERS: Final = (
    frozenset(range(0xC0, 0xD0)) | {0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF} | frozenset(range(0xE0, 0xF0)) | {_COM}
)


def strip_jpeg(data: bytes) -> bytes:
    """Return the JPEG bytes without metadata. Raises DamagedFileError if the file cannot be parsed to its end."""
    if data[:2] != b"\xff\xd8":
        raise DamagedFileError("missing start-of-image marker")
    out = bytearray(b"\xff\xd8")
    pos = 2
    seen_frame = False
    seen_scan = False
    while True:
        marker, pos = _read_marker(data, pos)
        if marker == _EOI:
            if not (seen_frame and seen_scan):
                raise DamagedFileError("end of image before a frame header and scan data")
            out += b"\xff\xd9"
            return bytes(out)
        if marker == _TEM:
            out += b"\xff\x01"
            continue
        if marker not in _LENGTH_MARKERS:
            raise DamagedFileError(f"marker 0x{marker:02X} is not valid at this position")
        seg_end = _segment_end(data, pos)
        if marker in _SOF_MARKERS:
            if seen_frame:
                raise DamagedFileError("more than one frame header")
            seen_frame = True
            out += _segment_bytes(marker, data, pos, seg_end)
            pos = seg_end
        elif marker == _SOS:
            if not seen_frame:
                raise DamagedFileError("scan data before a frame header")
            seen_scan = True
            out += _segment_bytes(marker, data, pos, seg_end)
            scan_end = _scan_end(data, seg_end)
            out += data[seg_end:scan_end]
            pos = scan_end
        elif _is_kept_application(marker, data[pos + 2 : seg_end]):
            out += _segment_bytes(marker, data, pos, seg_end)
            pos = seg_end
        elif (_APP_FIRST <= marker <= _APP_LAST) or marker == _COM:
            pos = seg_end
        else:
            out += _segment_bytes(marker, data, pos, seg_end)
            pos = seg_end


def _read_marker(data: bytes, pos: int) -> tuple[int, int]:
    """Read the marker at pos (fill bytes 0xFF are skipped). Returns the marker code and the position after it."""
    if pos >= len(data) or data[pos] != 0xFF:
        raise DamagedFileError("expected a marker")
    index = pos + 1
    while index < len(data) and data[index] == 0xFF:
        index += 1
    if index >= len(data):
        raise DamagedFileError("truncated marker")
    marker = data[index]
    if marker == 0x00 or _RST_FIRST <= marker <= _RST_LAST or marker == _SOI:
        raise DamagedFileError(f"marker 0x{marker:02X} is not valid at this position")
    return marker, index + 1


def _segment_end(data: bytes, pos: int) -> int:
    """End position (exclusive) of the segment whose length field starts at pos. Raises if it runs past the file."""
    if pos + 2 > len(data):
        raise DamagedFileError("truncated segment length")
    length = int.from_bytes(data[pos : pos + 2], "big")
    if length < 2:
        raise DamagedFileError("segment length below 2")
    end = pos + length
    if end > len(data):
        raise DamagedFileError("segment runs past the end of the file")
    return end


def _segment_bytes(marker: int, data: bytes, pos: int, seg_end: int) -> bytes:
    return b"\xff" + bytes([marker]) + data[pos:seg_end]


def _is_kept_application(marker: int, payload: bytes) -> bool:
    """True for the JFIF header (APP0 with identifier JFIF) and the ICC colour profile (APP2 ICC_PROFILE)."""
    if marker == _APP0:
        return payload.startswith(_JFIF_ID)
    if marker == _APP2:
        return payload.startswith(_ICC_ID)
    return False


def _scan_end(data: bytes, start: int) -> int:
    """Position of the marker that ends the entropy-coded scan data beginning at start.

    Inside scan data a 0xFF is followed by 0x00 (stuffed byte), by a restart marker, or by fill bytes before a marker.
    """
    index = start
    while True:
        found = data.find(b"\xff", index)
        if found == -1 or found + 1 >= len(data):
            raise DamagedFileError("scan data without a following marker")
        following = data[found + 1]
        if following == 0x00 or _RST_FIRST <= following <= _RST_LAST:
            index = found + 2
        elif following == 0xFF:
            index = found + 1
        else:
            return found
