"""Unit tests for JPEG metadata removal (design 5.7; REQ-002 BR-25, BR-26; AC-24, AC-25)."""

from __future__ import annotations

import pytest

from app.errors import DamagedFileError
from app.jpeg import strip_jpeg
from tests.images import (
    ADOBE_APP14,
    COMMENT,
    EOI,
    EXIF_WITH_GPS,
    IPTC_APP13,
    JFIF,
    JFXX_THUMBNAIL,
    OTHER_APP5,
    SCAN_DATA,
    SCAN_HEADER,
    SOI,
    XMP_PACKET,
    build_jpeg,
    segment,
)


@pytest.mark.ac("AC-24", "BR-25")
def test_removes_exif_xmp_iptc_comment_and_other_application_segments() -> None:
    metadata = [EXIF_WITH_GPS, XMP_PACKET, IPTC_APP13, COMMENT, ADOBE_APP14, OTHER_APP5, JFXX_THUMBNAIL]
    stripped = strip_jpeg(build_jpeg(metadata=metadata))
    assert stripped == build_jpeg()
    for marker in (b"Exif", b"GPS", b"xmpmeta", b"Photoshop", b"a comment", b"Adobe", b"JFXX", b"private"):
        assert marker not in stripped


@pytest.mark.ac("AC-24", "BR-25")
def test_keeps_jfif_and_icc_profile_and_the_scan_data_byte_for_byte() -> None:
    stripped = strip_jpeg(build_jpeg(metadata=[EXIF_WITH_GPS]))
    assert JFIF in stripped
    assert b"ICC_PROFILE" in stripped
    assert SCAN_HEADER + SCAN_DATA + EOI in stripped
    assert stripped.startswith(SOI)
    assert stripped.endswith(EOI)


@pytest.mark.ac("AC-24")
def test_stored_file_is_never_larger_than_the_uploaded_file() -> None:
    uploaded = build_jpeg(metadata=[EXIF_WITH_GPS, XMP_PACKET, COMMENT])
    assert len(strip_jpeg(uploaded)) < len(uploaded)


@pytest.mark.ac("AC-24")
def test_bytes_after_end_of_image_are_dropped() -> None:
    uploaded = build_jpeg(metadata=[EXIF_WITH_GPS]) + b"trailing private bytes"
    assert strip_jpeg(uploaded) == build_jpeg()


@pytest.mark.ac("AC-24")
def test_fill_bytes_before_a_marker_are_accepted_and_removed() -> None:
    uploaded = build_jpeg(metadata=[b"\xff\xff\xff" + EXIF_WITH_GPS])
    assert strip_jpeg(uploaded) == build_jpeg()


@pytest.mark.ac("AC-24")
def test_marker_segments_without_identifier_are_not_mistaken_for_jfif() -> None:
    not_jfif = segment(0xE0, b"XXXX\x00payload")
    assert strip_jpeg(build_jpeg(metadata=[not_jfif])) == build_jpeg()


@pytest.mark.ac("AC-24")
def test_scan_with_restart_markers_and_stuffed_bytes_is_copied_unchanged() -> None:
    scan = b"\xff\x00\xff\xd0\xff\x00\xff\xd1\x01\x02"
    stripped = strip_jpeg(build_jpeg(metadata=[COMMENT], scan=scan))
    assert SCAN_HEADER + scan + EOI in stripped


@pytest.mark.ac("AC-25", "BR-26")
@pytest.mark.parametrize(
    ("name", "damaged"),
    [
        ("missing start of image", b"\xff\xe0" + b"\x00\x04\x00\x00"),
        ("empty file", b""),
        ("segment length runs past the end", SOI + b"\xff\xe0\x00\x40JFIF"),
        ("segment length below two", SOI + b"\xff\xe0\x00\x01"),
        ("file ends inside the scan data (truncated)", build_jpeg()[:-10]),
        ("missing end of image", build_jpeg()[:-2]),
        ("end of image before scan data", SOI + JFIF + segment(0xC0, b"\x08\x00\x08\x00\x08\x01\x01\x11\x00") + EOI),
        ("scan data before a frame header", SOI + SCAN_HEADER + b"\x12\xff\xd9"),
        ("restart marker outside scan data", SOI + b"\xff\xd0" + build_jpeg()[2:]),
        ("stuffed byte outside scan data", SOI + b"\xff\x00" + build_jpeg()[2:]),
        ("second start of image", SOI + SOI + build_jpeg()[2:]),
        (
            "two frame headers",
            build_jpeg()[:-2].replace(SCAN_HEADER, segment(0xC0, b"\x08\x00\x08\x00\x08\x01\x01\x11\x00") + SCAN_HEADER)
            + EOI,
        ),
        ("unknown marker at this position", SOI + b"\xff\x02" + build_jpeg()[2:]),
        ("byte where a marker is expected", SOI + b"\x00\x00" + build_jpeg()[2:]),
    ],
)
def test_damaged_jpeg_is_refused(name: str, damaged: bytes) -> None:
    with pytest.raises(DamagedFileError):
        strip_jpeg(damaged)


@pytest.mark.ac("AC-24")
def test_jpeg_with_a_standalone_temporary_marker_is_accepted() -> None:
    uploaded = build_jpeg(metadata=[b"\xff\x01"])
    assert strip_jpeg(uploaded) == build_jpeg(metadata=[b"\xff\x01"])
