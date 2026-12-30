"""The 14,000,000-byte request body limit (REQ-002 BR-27, AC-29) over HTTP.

The limit applies to the body of an upload (POST /photos) and of a file replacement (PUT /photos/{id}/file) only.
PATCH is not refused with FILE_TOO_LARGE; only the Waitress transport ceiling applies to it.

The bodies are padded with an unknown JSON field, so the decoded file stays small (a valid JPEG of a few hundred
bytes) and only the size of the body decides the outcome. Each refused request checks that nothing is stored or changed.
"""

from __future__ import annotations

import http.client
import io
import json
from typing import Any

import pytest
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Response

from tests.fake_user_service import FakeAccount
from tests.images import build_jpeg
from tests.support import ApiClient, b64, photo_count, photo_row, stored_files

UPLOAD = "/api/v1/photos"
BODY_LIMIT = 14_000_000
FILE_TOO_LARGE = [("contentBase64", "FILE_TOO_LARGE")]
TOO_LARGE_MESSAGE = "The request body is too large."


def _padded_body(fields: dict[str, Any], total: int) -> bytes:
    """A JSON object of exactly `total` bytes: `fields` plus an unknown field `pad` (ignored by the service)."""
    empty_pad = len(json.dumps({**fields, "pad": ""}).encode("utf-8"))
    assert total >= empty_pad
    body = json.dumps({**fields, "pad": "x" * (total - empty_pad)}).encode("utf-8")
    assert len(body) == total
    return body


@pytest.mark.ac("AC-29", "BR-27")
def test_upload_body_of_one_byte_over_the_limit_is_file_too_large_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    body = _padded_body({"name": "Padded", "contentBase64": b64(build_jpeg())}, BODY_LIMIT + 1)

    response = api.post(UPLOAD, raw=body, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == FILE_TOO_LARGE
    assert response.error_details[0]["message"] == TOO_LARGE_MESSAGE
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("AC-29", "BR-27")
def test_upload_body_of_exactly_the_limit_is_accepted(api: ApiClient, admin: FakeAccount, settings: Any) -> None:
    body = _padded_body({"name": "Padded", "contentBase64": b64(build_jpeg())}, BODY_LIMIT)

    response = api.post(UPLOAD, raw=body, token=admin.token)

    assert response.status == 201
    assert response.json["sizeBytes"] == len(build_jpeg())
    assert photo_count(settings.db_path) == 1


@pytest.mark.ac("AC-29", "BR-27")
def test_replacement_body_of_one_byte_over_the_limit_is_file_too_large_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)
    body = _padded_body({"name": "Changed", "contentBase64": b64(build_jpeg())}, BODY_LIMIT + 1)

    response = api.put(f"/api/v1/photos/{photo['id']}/file", raw=body, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == FILE_TOO_LARGE
    assert response.error_details[0]["message"] == TOO_LARGE_MESSAGE
    assert photo_row(settings.db_path, photo["id"]) == row_before
    assert stored_files(settings.storage_dir) == files_before


@pytest.mark.ac("AC-29", "BR-27")
def test_replacement_body_of_exactly_the_limit_is_accepted(api: ApiClient, admin: FakeAccount, make_photo: Any) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    body = _padded_body({"name": "Limit", "contentBase64": b64(build_jpeg())}, BODY_LIMIT)

    response = api.put(f"/api/v1/photos/{photo['id']}/file", raw=body, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "Limit"


@pytest.mark.ac("BR-27", "AC-29")
def test_patch_body_above_the_limit_is_not_refused_as_file_too_large(
    api: ApiClient, admin: FakeAccount, make_photo: Any
) -> None:
    """PATCH has no 14,000,000-byte limit (BR-27): an oversized body with a small valid change is applied."""
    photo = make_photo(admin, build_jpeg(), name="Before")
    body = _padded_body({"name": "Renamed"}, BODY_LIMIT + 1)

    response = api.patch(f"/api/v1/photos/{photo['id']}", raw=body, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "Renamed"


def _oversized_body_that_is_not_json() -> bytes:
    """One byte over the limit and not valid JSON: the size check must run before any JSON parse (BR-27)."""
    body = b"{" + b"x" * BODY_LIMIT
    assert len(body) == BODY_LIMIT + 1
    return body


@pytest.mark.ac("AC-29", "BR-27")
@pytest.mark.parametrize("method", ["POST", "PUT"])
def test_oversized_body_that_is_not_json_is_file_too_large_before_the_json_parse_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any, method: str
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)
    path = UPLOAD if method == "POST" else f"/api/v1/photos/{photo['id']}/file"

    response = api.call(method, path, raw=_oversized_body_that_is_not_json(), token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == FILE_TOO_LARGE
    assert photo_count(settings.db_path) == 1
    assert photo_row(settings.db_path, photo["id"]) == row_before
    assert stored_files(settings.storage_dir) == files_before


class _RecordingBody(io.BytesIO):
    """A request body that counts the reads made on it, to show that the application did not read it."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.read_calls = 0

    def read(self, size: int | None = -1, /) -> bytes:
        self.read_calls += 1
        return super().read(size)

    def readinto(self, buffer: Any, /) -> int:
        self.read_calls += 1
        return super().readinto(buffer)


@pytest.mark.ac("AC-29", "BR-27")
def test_declared_length_above_the_limit_is_refused_without_reading_the_body(
    application: Any, admin: FakeAccount, settings: Any
) -> None:
    """The Content-Length header is above the limit, the body that follows is small and valid. It is refused as
    FILE_TOO_LARGE and never read (the body would be accepted if the declared length were not checked)."""
    small_valid_body = json.dumps({"name": "Small", "contentBase64": b64(build_jpeg())}).encode("utf-8")
    body = _RecordingBody(small_valid_body)

    response = application.test_client().post(
        UPLOAD,
        input_stream=body,
        # The declared length. content_length= is not used: the test client overwrites it with the stream length.
        environ_overrides={"CONTENT_LENGTH": str(BODY_LIMIT + 1)},
        content_type="application/json",
        headers={"Authorization": f"Bearer {admin.token}"},
    )

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in error["details"]] == FILE_TOO_LARGE
    assert body.read_calls == 0
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("AC-29", "BR-27")
def test_body_without_content_length_over_the_limit_is_read_and_then_refused(
    application: Any, admin: FakeAccount, settings: Any
) -> None:
    """No CONTENT_LENGTH, and the server marks the body as terminated by its end: the declared-length check cannot
    apply, so the body is read and its length is checked (the fallback in app.routes). The body is not valid JSON, so
    it is refused before the parse."""
    body = _RecordingBody(_oversized_body_that_is_not_json())
    environ = EnvironBuilder(
        path=UPLOAD,
        method="POST",
        content_type="application/json",
        headers={"Authorization": f"Bearer {admin.token}"},
    ).get_environ()
    environ.pop("CONTENT_LENGTH", None)
    environ["wsgi.input"] = body
    environ["wsgi.input_terminated"] = True  # the server signals an unbounded body, read to end of stream

    response = Response.from_app(application, environ)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in error["details"]] == FILE_TOO_LARGE
    assert body.read_calls >= 1
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("AC-29", "BR-27")
def test_chunked_oversized_body_is_file_too_large_end_to_end_through_waitress(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    """End to end through Waitress: a chunked body is de-chunked and given CONTENT_LENGTH before Flask runs, so the
    declared-length check refuses it. The body is not valid JSON, so the refusal also shows the size check runs before
    the parse. The no-Content-Length fallback is covered by test_body_without_content_length_over_the_limit."""
    chunk_size = 64 * 1024
    body = _oversized_body_that_is_not_json()
    chunks = (body[start : start + chunk_size] for start in range(0, len(body), chunk_size))

    connection = http.client.HTTPConnection(api.host, api.port, timeout=30)
    try:
        connection.request(
            "POST",
            UPLOAD,
            body=chunks,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin.token}",
                "Transfer-Encoding": "chunked",
            },
            encode_chunked=True,
        )
        raw_response = connection.getresponse()
        status = raw_response.status
        data = json.loads(raw_response.read())
    finally:
        connection.close()

    assert status == 400
    assert data["error"]["code"] == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in data["error"]["details"]] == FILE_TOO_LARGE
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()
