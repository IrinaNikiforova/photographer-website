"""Builders for small JPEG and PNG files used by the tests. The bytes are generated in code; no binary file is stored.

The files are structurally valid (markers, lengths, chunk CRCs) but the image data is not a decodable picture. The
service does not decode images (ADR-0008, consequences), so this is enough to test the rules.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence
from typing import Final

SOI: Final = b"\xff\xd8"
EOI: Final = b"\xff\xd9"
# Scan data with a stuffed 0xFF 0x00, a restart marker inside the scan, and a final byte that is not 0xFF.
SCAN_DATA: Final = b"\x12\x34\xff\x00\x56\xff\xd0\x78\x9a\xff\x00\xbc"


def segment(marker: int, payload: bytes) -> bytes:
    """A JPEG marker segment: FF xx, the two-byte length (counting itself), then the payload."""
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


JFIF: Final = segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
ICC_PROFILE: Final = segment(0xE2, b"ICC_PROFILE\x00\x01\x01" + b"sRGB-profile-bytes")
RESTART_INTERVAL: Final = segment(0xDD, b"\x00\x01")
QUANTIZATION: Final = segment(0xDB, b"\x00" + bytes(range(1, 65)))
FRAME_HEADER: Final = segment(0xC0, b"\x08\x00\x08\x00\x08\x01\x01\x11\x00")
HUFFMAN_TABLE: Final = segment(0xC4, b"\x00" + bytes(16))
SCAN_HEADER: Final = segment(0xDA, b"\x01\x01\x00\x00\x3f\x00")

# Metadata segments that must be removed (REQ-002 BR-25; design 5.7).
EXIF_WITH_GPS: Final = segment(0xE1, b"Exif\x00\x00MM\x00\x2a\x00\x00\x00\x08GPS:52.5200N,13.4050E")
XMP_PACKET: Final = segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta>GPS-XMP</x:xmpmeta>")
IPTC_APP13: Final = segment(0xED, b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x04IPTC")
COMMENT: Final = segment(0xFE, b"a comment that names a place")
ADOBE_APP14: Final = segment(0xEE, b"Adobe\x00\x64\x00\x00\x00\x00\x00")
JFXX_THUMBNAIL: Final = segment(0xE0, b"JFXX\x00\x10thumbnail-bytes")
OTHER_APP5: Final = segment(0xE5, b"private-application-data")


def build_jpeg(*, metadata: Sequence[bytes] = (), scan: bytes = SCAN_DATA) -> bytes:
    """A JPEG with JFIF and ICC segments, the given metadata segments after JFIF, then the frame, tables and scan.

    build_jpeg() with no metadata is the expected stored file for a JPEG built with metadata.
    """
    return b"".join(
        [
            SOI,
            JFIF,
            *metadata,
            ICC_PROFILE,
            RESTART_INTERVAL,
            QUANTIZATION,
            FRAME_HEADER,
            HUFFMAN_TABLE,
            SCAN_HEADER,
            scan,
            EOI,
        ]
    )


def jpeg_of_size(size: int) -> bytes:
    """A JPEG of exactly `size` bytes (the scan data is padded)."""
    base = len(build_jpeg(scan=b""))
    if size < base:
        raise ValueError("size is smaller than the smallest JPEG")
    return build_jpeg(scan=b"\x12" * (size - base))


PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"


def chunk(chunk_type: bytes, data: bytes) -> bytes:
    """A PNG chunk: length, type, data and the CRC-32 of type and data."""
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


IHDR: Final = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
GAMA: Final = chunk(b"gAMA", struct.pack(">I", 45455))
IEND: Final = chunk(b"IEND", b"")
TEXT_CHUNK: Final = chunk(b"tEXt", b"Comment\x00GPS 52.5200N")
ZTXT_CHUNK: Final = chunk(b"zTXt", b"Author\x00\x00" + zlib.compress(b"someone"))
ITXT_CHUNK: Final = chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<x:xmpmeta/>")
EXIF_CHUNK: Final = chunk(b"eXIf", b"MM\x00\x2aGPS-EXIF")
TIME_CHUNK: Final = chunk(b"tIME", struct.pack(">HBBBBB", 2026, 12, 10, 12, 0, 0))
PHYS_CHUNK: Final = chunk(b"pHYs", struct.pack(">IIB", 2835, 2835, 1))
PNG_METADATA: Final = (TEXT_CHUNK, ZTXT_CHUNK, ITXT_CHUNK, EXIF_CHUNK, TIME_CHUNK, PHYS_CHUNK)


def build_png(*, metadata: Sequence[bytes] = (), idat: bytes | None = None) -> bytes:
    """A 1x1 PNG with a gAMA chunk, the given metadata chunks, one IDAT and IEND.

    build_png() with no metadata is the expected stored file for a PNG built with metadata.
    """
    data = zlib.compress(b"\x00\xff\x00\x00") if idat is None else idat
    return b"".join([PNG_SIGNATURE, IHDR, GAMA, *metadata, chunk(b"IDAT", data), IEND])


def png_of_size(size: int) -> bytes:
    """A PNG of exactly `size` bytes (the IDAT data is padded)."""
    base = len(build_png(idat=b""))
    if size < base:
        raise ValueError("size is smaller than the smallest PNG")
    return build_png(idat=b"\x00" * (size - base))


def chunk_types(png: bytes) -> list[bytes]:
    """The chunk types of a PNG in file order (test helper; assumes a well-formed file)."""
    types: list[bytes] = []
    pos = len(PNG_SIGNATURE)
    while pos < len(png):
        length = int.from_bytes(png[pos : pos + 4], "big")
        types.append(png[pos + 4 : pos + 8])
        pos += 12 + length
    return types
