"""Unit tests for the decoding and format checks of uploaded content (BR-11, BR-26; AC-12, AC-25; ADR-0008)."""

from __future__ import annotations

import base64

import pytest

from app.errors import ApiError, DetailCode, ErrorCode
from app.jpeg import strip_jpeg
from app.media import MAX_ENCODED_CHARS, MAX_PHOTO_BYTES, ContentType, prepare_photo
from app.png import strip_png
from tests.images import EXIF_WITH_GPS, PNG_METADATA, build_jpeg, build_png, chunk, jpeg_of_size, png_of_size, segment


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _segments_totalling(marker: int, total: int) -> bytes:
    """Consecutive JPEG segments with the given marker whose combined length is exactly `total` bytes."""
    count = -(-total // 65535)  # each segment is at most 65,535 bytes long (two-byte length field)
    base, extra = divmod(total, count)
    sizes = [base + (1 if index < extra else 0) for index in range(count)]
    return b"".join(segment(marker, b"x" * (size - 4)) for size in sizes)


def _detail(error: ApiError) -> tuple[str, str]:
    assert error.status == 400
    assert error.code is ErrorCode.VALIDATION_FAILED
    assert len(error.details) == 1
    return error.details[0].field, str(error.details[0].code)


@pytest.mark.ac("BR-11")
def test_encoded_limit_is_the_base64_length_of_ten_million_bytes() -> None:
    assert MAX_PHOTO_BYTES == 10_000_000
    assert MAX_ENCODED_CHARS == 13_333_336
    assert len(_b64(b"\x00" * MAX_PHOTO_BYTES)) == MAX_ENCODED_CHARS


@pytest.mark.ac("AC-12")
def test_jpeg_of_exactly_ten_million_bytes_is_accepted() -> None:
    prepared = prepare_photo(_b64(jpeg_of_size(MAX_PHOTO_BYTES)))
    assert prepared.content_type is ContentType.JPEG
    assert len(prepared.content) == MAX_PHOTO_BYTES


@pytest.mark.ac("AC-12")
def test_jpeg_of_ten_million_and_one_bytes_is_refused_as_too_large() -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(jpeg_of_size(MAX_PHOTO_BYTES + 1)))
    assert _detail(caught.value) == ("contentBase64", "FILE_TOO_LARGE")


@pytest.mark.ac("AC-12")
def test_png_of_ten_million_and_one_bytes_is_refused_as_too_large() -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(png_of_size(MAX_PHOTO_BYTES + 1)))
    assert _detail(caught.value) == ("contentBase64", "FILE_TOO_LARGE")


@pytest.mark.ac("AC-12")
def test_text_longer_than_the_encoded_limit_is_refused_without_decoding() -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo("A" * (MAX_ENCODED_CHARS + 4))
    assert _detail(caught.value) == ("contentBase64", "FILE_TOO_LARGE")


@pytest.mark.ac("AC-12")
@pytest.mark.parametrize(
    "content",
    [b"GIF89a" + b"\x00" * 20, b"%PDF-1.7 not a photo", b"BM\x00\x00", b"\xff\xd8", b""],
    ids=["gif", "pdf", "bmp", "two-bytes", "empty"],
)
def test_file_that_is_not_jpeg_or_png_is_refused(content: bytes) -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(content))
    assert _detail(caught.value) == ("contentBase64", "UNSUPPORTED_FILE_FORMAT")


@pytest.mark.ac("AC-25")
def test_damaged_jpeg_and_png_are_refused_as_unsupported_format() -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(build_jpeg()[:-10]))
    assert _detail(caught.value) == ("contentBase64", "UNSUPPORTED_FILE_FORMAT")
    with pytest.raises(ApiError) as caught_png:
        prepare_photo(_b64(build_png()[:-6]))
    assert _detail(caught_png.value) == ("contentBase64", "UNSUPPORTED_FILE_FORMAT")


@pytest.mark.ac("AC-12", "BR-11")
@pytest.mark.parametrize("marker", [0xE1, 0xFE], ids=["app1-segments", "comment-segments"])
def test_jpeg_over_the_limit_before_metadata_removal_is_refused_even_though_stripped_it_is_within_it(
    marker: int,
) -> None:
    """The size is checked on the uploaded bytes (BR-11, OQ-125). The padding is removed by strip_jpeg."""
    padding = _segments_totalling(marker, MAX_PHOTO_BYTES + 1 - len(build_jpeg()))
    uploaded = build_jpeg(metadata=[padding])
    assert len(uploaded) == MAX_PHOTO_BYTES + 1
    assert len(strip_jpeg(uploaded)) < MAX_PHOTO_BYTES

    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(uploaded))
    assert _detail(caught.value) == ("contentBase64", "FILE_TOO_LARGE")


@pytest.mark.ac("AC-12", "BR-11")
def test_png_over_the_limit_with_a_large_text_chunk_is_refused_even_though_stripped_it_is_within_it() -> None:
    """The size is checked on the uploaded bytes (BR-11, OQ-125). The tEXt chunk is removed by strip_png."""
    data_length = MAX_PHOTO_BYTES + 1 - len(build_png()) - 12  # 12 bytes: length, type and CRC of a chunk
    text = chunk(b"tEXt", b"Comment\x00" + b"x" * (data_length - len(b"Comment\x00")))
    uploaded = build_png(metadata=[text])
    assert len(uploaded) == MAX_PHOTO_BYTES + 1
    assert len(strip_png(uploaded)) < MAX_PHOTO_BYTES

    with pytest.raises(ApiError) as caught:
        prepare_photo(_b64(uploaded))
    assert _detail(caught.value) == ("contentBase64", "FILE_TOO_LARGE")


@pytest.mark.ac("AC-24")
def test_metadata_is_removed_from_jpeg_and_png_before_storage() -> None:
    jpeg = prepare_photo(_b64(build_jpeg(metadata=[EXIF_WITH_GPS])))
    assert jpeg.content == build_jpeg()
    png = prepare_photo(_b64(build_png(metadata=PNG_METADATA)))
    assert png.content == build_png()
    assert png.content_type is ContentType.PNG


@pytest.mark.ac("AC-12")
@pytest.mark.parametrize("text", ["not base64!", "AAAA BBBB", "QUJD\n"], ids=["symbols", "space", "newline"])
def test_content_that_is_not_strict_base64_is_refused_as_invalid(text: str) -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo(text)
    assert _detail(caught.value) == ("contentBase64", "INVALID")


@pytest.mark.ac("AC-12")
def test_base64_with_wrong_padding_is_refused_as_invalid() -> None:
    with pytest.raises(ApiError) as caught:
        prepare_photo("QUJDR")
    assert _detail(caught.value) == ("contentBase64", "INVALID")


def test_detail_code_enum_values_match_the_contract() -> None:
    assert {str(code) for code in DetailCode} == {
        "REQUIRED",
        "INVALID",
        "TOO_LONG",
        "UNSUPPORTED_FILE_FORMAT",
        "FILE_TOO_LARGE",
        "NOT_SELECTABLE",
        "NO_UPDATABLE_FIELD",
    }
