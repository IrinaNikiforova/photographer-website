"""Metadata removal and damaged files over HTTP: AC-24, AC-25 (REQ-002 BR-25, BR-26; design 5.7; ADR-0008 decision 7).

The stored bytes are read back through GET /photos/{id}/content, so the check covers what the client receives.
"""

from __future__ import annotations

import base64
from typing import Any

import pytest

from tests.fake_user_service import FakeAccount
from tests.images import (
    COMMENT,
    EXIF_WITH_GPS,
    IPTC_APP13,
    PNG_METADATA,
    XMP_PACKET,
    build_jpeg,
    build_png,
)
from tests.support import ApiClient, b64, photo_count, photo_row, stored_files

UPLOAD = "/api/v1/photos"


def _content(api: ApiClient, token: str, photo_id: str) -> bytes:
    response = api.get(f"/api/v1/photos/{photo_id}/content", token=token)
    assert response.status == 200
    return base64.b64decode(response.json["contentBase64"])


@pytest.mark.ac("AC-24", "BR-25")
def test_jpeg_with_exif_xmp_iptc_and_comment_is_stored_without_them(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    uploaded = build_jpeg(metadata=[EXIF_WITH_GPS, XMP_PACKET, IPTC_APP13, COMMENT])

    photo = make_photo(admin, uploaded, name="Street", selected=member)

    stored = _content(api, member.token, photo["id"])
    assert stored == build_jpeg()
    assert photo["sizeBytes"] == len(uploaded)
    assert photo["sizeBytes"] > len(stored)
    assert _content(api, admin.token, photo["id"]) == stored
    for marker in (b"GPS", b"xmpmeta", b"Photoshop", b"comment"):
        assert marker not in stored


@pytest.mark.ac("AC-24", "BR-11", "BR-25")
def test_replacement_size_bytes_is_the_uploaded_size_before_metadata_removal(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    uploaded = build_jpeg(metadata=[EXIF_WITH_GPS, COMMENT])

    replaced = api.put(f"/api/v1/photos/{photo['id']}/file", body={"contentBase64": b64(uploaded)}, token=admin.token)

    stored = _content(api, member.token, photo["id"])
    assert replaced.status == 200
    assert stored == build_jpeg()
    assert replaced.json["sizeBytes"] == len(uploaded)
    assert replaced.json["sizeBytes"] > len(stored)
    assert api.get(f"/api/v1/photos/{photo['id']}", token=admin.token).json["sizeBytes"] == len(uploaded)


@pytest.mark.ac("AC-24", "BR-25")
def test_png_with_text_exif_time_and_physical_size_chunks_is_stored_without_them(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_png(metadata=PNG_METADATA), name="Chart", selected=member)

    stored = _content(api, member.token, photo["id"])

    assert stored == build_png()
    assert photo["contentType"] == "image/png"
    assert b"eXIf" not in stored and b"tEXt" not in stored and b"pHYs" not in stored


@pytest.mark.ac("AC-24", "BR-25")
def test_replacement_file_with_metadata_is_stored_without_it(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)

    replaced = api.put(
        f"/api/v1/photos/{photo['id']}/file",
        body={"contentBase64": b64(build_jpeg(metadata=[EXIF_WITH_GPS, COMMENT]))},
        token=admin.token,
    )

    assert replaced.status == 200
    assert _content(api, member.token, photo["id"]) == build_jpeg()


@pytest.mark.ac("AC-25", "BR-26")
def test_truncated_jpeg_is_refused_and_nothing_is_stored(api: ApiClient, admin: FakeAccount, settings: Any) -> None:
    truncated = build_jpeg()[:-10]

    response = api.post(UPLOAD, body={"name": "Damaged", "contentBase64": b64(truncated)}, token=admin.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("contentBase64", "UNSUPPORTED_FILE_FORMAT")]
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("AC-25", "BR-26")
def test_png_with_a_bad_checksum_is_refused_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    good = build_png()
    corrupted = good[:-1] + bytes([good[-1] ^ 0x01])

    response = api.post(UPLOAD, body={"name": "Damaged", "contentBase64": b64(corrupted)}, token=admin.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("contentBase64", "UNSUPPORTED_FILE_FORMAT")]
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("AC-25", "BR-26")
def test_damaged_replacement_leaves_the_stored_photo_unchanged(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    before: dict[str, Any] | None = photo_row(settings.db_path, photo["id"])
    files_before: set[str] = stored_files(settings.storage_dir)

    response = api.put(
        f"/api/v1/photos/{photo['id']}/file",
        body={"contentBase64": b64(build_png()[:-6])},
        token=admin.token,
    )

    assert response.status == 400
    assert response.error_details[0]["code"] == "UNSUPPORTED_FILE_FORMAT"
    assert photo_row(settings.db_path, photo["id"]) == before
    assert stored_files(settings.storage_dir) == files_before
