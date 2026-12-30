"""Upload by an ADMIN over HTTP: AC-1, AC-2, AC-12, AC-13, AC-22, AC-23 (REQ-002), ADR-0008.

Each refused upload checks that nothing is stored: no row in the photos table and no file in the photo directory.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.media import MAX_ENCODED_CHARS
from tests.fake_user_service import FakeAccount, FakeUserService
from tests.images import build_jpeg, build_png, jpeg_of_size
from tests.support import ApiClient, b64, body_over_application_limit, photo_count, photo_row, stored_files

UPLOAD = "/api/v1/photos"
MAX_BYTES = 10_000_000


def _assert_nothing_stored(settings_db: Path, storage_dir: Path) -> None:
    assert photo_count(settings_db) == 0
    assert stored_files(storage_dir) == set()


@pytest.mark.ac("AC-1", "BR-1", "BR-3", "BR-4", "BR-5", "BR-11", "BR-14")
def test_admin_uploads_a_jpeg_with_a_name_and_selects_an_active_user(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    other_member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Beach", selected=member)

    assert photo["name"] == "Beach"
    assert photo["contentType"] == "image/jpeg"
    assert photo["sizeBytes"] == len(build_jpeg())
    assert photo["selectedUserId"] == member.id
    assert photo["uploadedByUserId"] == admin.id
    assert photo["likeCount"] == 0
    assert "likedByMe" not in photo
    assert photo_row(settings.db_path, photo["id"]) is not None

    path = f"/api/v1/photos/{photo['id']}"
    assert api.get(path, token=admin.token).status == 200
    assert api.get(path, token=member.token).status == 200
    assert api.get(path, token=other_member.token).status == 403
    assert api.get(path, token=other_admin.token).status == 403


@pytest.mark.ac("AC-2", "BR-2")
def test_user_token_cannot_upload_and_nothing_is_stored(api: ApiClient, member: FakeAccount, settings: Any) -> None:
    response = api.post(UPLOAD, body={"name": "Beach", "contentBase64": b64(build_jpeg())}, token=member.token)

    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-2", "BR-2", "BR-11")
def test_user_posting_an_oversized_body_is_403_because_the_body_is_not_read(
    api: ApiClient, member: FakeAccount, settings: Any
) -> None:
    response = api.post(UPLOAD, raw=body_over_application_limit(), token=member.token)

    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-12", "BR-11")
def test_file_that_is_not_jpeg_or_png_is_refused_with_400_and_a_detail_code(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    gif = b"GIF89a" + b"\x00" * 64
    response = api.post(UPLOAD, body={"name": "Animation", "contentBase64": b64(gif)}, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("contentBase64", "UNSUPPORTED_FILE_FORMAT")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-13", "BR-13", "BR-14")
def test_blocked_user_cannot_be_selected_at_upload_and_the_lookup_is_made(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, user_service: FakeUserService, settings: Any
) -> None:
    """A BLOCKED USER is refused with NOT_SELECTABLE, as an ADMIN target is; the status comes from user-service."""
    user_service.set_status(member, "BLOCKED")

    response = api.post(
        UPLOAD,
        body={"name": "Beach", "contentBase64": b64(build_jpeg()), "selectedUserId": member.id},
        token=admin.token,
    )

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("selectedUserId", "NOT_SELECTABLE")]
    assert user_service.paths_called(f"/api/v1/users/{member.id}") == 1
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-12", "BR-11")
def test_base64_text_longer_than_the_encoded_limit_is_refused_as_too_large_not_a_server_error(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    """The text is one character over the base64 length of 10,000,000 bytes but well under the body limit."""
    too_long = "A" * (MAX_ENCODED_CHARS + 1)

    response = api.post(UPLOAD, body={"name": "Long", "contentBase64": too_long}, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("contentBase64", "FILE_TOO_LARGE")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-12", "BR-11")
def test_replacement_with_a_file_over_the_limit_is_refused_as_too_large_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    path = f"/api/v1/photos/{photo['id']}/file"
    stored_before = stored_files(settings.storage_dir)

    refused = api.put(path, body={"contentBase64": b64(jpeg_of_size(MAX_BYTES + 1))}, token=admin.token)
    too_long = api.put(path, body={"contentBase64": "A" * (MAX_ENCODED_CHARS + 1)}, token=admin.token)

    assert [refused.status, too_long.status] == [400, 400]
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("contentBase64", "FILE_TOO_LARGE")]
    assert [(d["field"], d["code"]) for d in too_long.error_details] == [("contentBase64", "FILE_TOO_LARGE")]
    assert stored_files(settings.storage_dir) == stored_before
    after = api.get(path.removesuffix("/file"), token=admin.token).json
    assert after["sizeBytes"] == photo["sizeBytes"]
    assert after["name"] == "Kept"


@pytest.mark.ac("AC-12", "BR-11", "OQ-068")
def test_file_of_ten_million_and_one_bytes_is_refused_as_too_large(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    response = api.post(
        UPLOAD,
        body={"name": "Huge", "contentBase64": b64(jpeg_of_size(MAX_BYTES + 1))},
        token=admin.token,
    )

    assert response.status == 400
    assert response.error_details[0]["code"] == "FILE_TOO_LARGE"
    assert response.error_details[0]["field"] == "contentBase64"
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-12", "BR-11", "OQ-068")
def test_file_of_exactly_ten_million_bytes_is_accepted(admin: FakeAccount, make_photo: Any) -> None:
    photo = make_photo(admin, jpeg_of_size(MAX_BYTES), name="Limit")
    assert photo["sizeBytes"] == MAX_BYTES


@pytest.mark.ac("AC-12", "BR-11")
def test_png_file_is_accepted_by_magic_bytes_whatever_the_client_says(
    api: ApiClient, admin: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_png(), name="Diagram")
    assert photo["contentType"] == "image/png"


@pytest.mark.ac("AC-13", "BR-14", "BR-13")
@pytest.mark.parametrize("target", ["admin", "blocked", "unknown"])
def test_selected_account_that_is_admin_blocked_or_unknown_is_refused(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    user_service: FakeUserService,
    settings: Any,
    target: str,
) -> None:
    if target == "blocked":
        user_service.set_status(member, "BLOCKED")
        selected_id = member.id
    elif target == "admin":
        selected_id = other_admin.id
    else:
        selected_id = "00000000-0000-4000-8000-00000000abcd"
    response = api.post(
        UPLOAD,
        body={"name": "Beach", "contentBase64": b64(build_jpeg()), "selectedUserId": selected_id},
        token=admin.token,
    )

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("selectedUserId", "NOT_SELECTABLE")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("AC-13")
def test_malformed_selected_user_id_is_invalid_and_not_looked_up(
    api: ApiClient, admin: FakeAccount, user_service: FakeUserService
) -> None:
    response = api.post(
        UPLOAD,
        body={"name": "Beach", "contentBase64": b64(build_jpeg()), "selectedUserId": "someone"},
        token=admin.token,
    )

    assert response.status == 400
    assert response.error_details[0]["field"] == "selectedUserId"
    assert response.error_details[0]["code"] == "INVALID"
    assert user_service.paths_called("/api/v1/users/someone") == 0


@pytest.mark.ac("AC-22", "BR-13")
def test_photo_uploaded_without_a_selected_user_is_visible_only_to_the_admin_until_one_is_set(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Later")
    assert photo["selectedUserId"] is None
    path = f"/api/v1/photos/{photo['id']}"
    assert api.get(path, token=admin.token).status == 200
    assert api.get(path, token=member.token).status == 403
    assert api.get("/api/v1/photos", token=member.token).json["items"] == []

    updated = api.patch(path, body={"selectedUserId": member.id}, token=admin.token)
    assert updated.status == 200
    assert api.get(path, token=member.token).status == 200


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("body", [{"contentBase64": "QUJD"}, {"name": "   ", "contentBase64": "QUJD"}])
def test_upload_without_a_photo_name_is_refused_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any, body: dict[str, str]
) -> None:
    response = api.post(UPLOAD, body=body, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details[0]["field"] == "name"
    assert response.error_details[0]["code"] == "REQUIRED"
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22")
def test_name_longer_than_128_characters_is_stored_truncated_to_128(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    response = api.post(UPLOAD, body={"name": "x" * 129, "contentBase64": b64(build_jpeg())}, token=admin.token)

    assert response.status == 201
    assert response.json["name"] == "x" * 128
    assert photo_row(settings.db_path, response.json["id"])["name"] == "x" * 128


@pytest.mark.ac("AC-26", "BR-22")
def test_name_is_taken_from_a_200_character_file_name_and_truncated_to_128(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    response = api.post(
        UPLOAD, body={"fileName": "y" * 200 + ".jpg", "contentBase64": b64(build_jpeg())}, token=admin.token
    )

    assert response.status == 201
    assert response.json["name"] == "y" * 128
    assert photo_row(settings.db_path, response.json["id"])["name"] == "y" * 128


@pytest.mark.ac("AC-26", "BR-22")
def test_upload_with_file_name_only_takes_the_name_from_the_file_name_without_extension(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    """The name is fileName without its extension (contract 1.0.1, design 5.9); the extension is not stored."""
    response = api.post(
        UPLOAD, body={"fileName": "Beach sunset.jpg", "contentBase64": b64(build_jpeg())}, token=admin.token
    )

    assert response.status == 201
    assert response.json["name"] == "Beach sunset"
    assert photo_row(settings.db_path, response.json["id"])["name"] == "Beach sunset"


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize(
    "body",
    [
        {"contentBase64": "QUJD"},
        {"fileName": ".jpg", "contentBase64": "QUJD"},
        {"fileName": "   ", "contentBase64": "QUJD"},
        {"fileName": "", "contentBase64": "QUJD"},
    ],
    ids=["neither-field", "file-name-empty-after-extension", "file-name-blank", "file-name-empty"],
)
def test_upload_with_neither_name_nor_usable_file_name_is_400_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any, body: dict[str, str]
) -> None:
    response = api.post(UPLOAD, body=body, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "REQUIRED")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22")
def test_name_takes_priority_over_file_name_when_both_are_sent(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    response = api.post(
        UPLOAD,
        body={"name": "Chosen", "fileName": "Other.jpg", "contentBase64": b64(build_jpeg())},
        token=admin.token,
    )

    assert response.status == 201
    assert response.json["name"] == "Chosen"
    assert photo_row(settings.db_path, response.json["id"])["name"] == "Chosen"


@pytest.mark.ac("AC-26", "BR-22")
@pytest.mark.parametrize(
    ("file_name", "expected"),
    [
        ("dir.v2/photo.jpg", "photo"),
        ("dir.v2/photo", "photo"),
        ("holiday/beach", "beach"),
        ("C:\\photos.v2\\beach.png", "beach"),
    ],
    ids=["dot-in-directory-with-extension", "dot-in-directory-no-extension", "slash-path", "windows-path"],
)
def test_upload_takes_the_name_from_the_base_name_of_a_path_without_its_extension(
    api: ApiClient, admin: FakeAccount, settings: Any, file_name: str, expected: str
) -> None:
    body = {"fileName": file_name, "contentBase64": b64(build_jpeg())}
    response = api.post(UPLOAD, body=body, token=admin.token)

    assert response.status == 201
    assert response.json["name"] == expected
    assert photo_row(settings.db_path, response.json["id"])["name"] == expected


@pytest.mark.ac("AC-23", "BR-22")
def test_upload_whose_path_base_name_is_only_an_extension_is_refused_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    response = api.post(UPLOAD, body={"fileName": "dir.v2/.jpg", "contentBase64": b64(build_jpeg())}, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "REQUIRED")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize(
    ("file_name", "code"),
    [("", "INVALID"), ("   ", "INVALID"), (5, "INVALID")],
    ids=["empty", "blank", "not-a-string"],
)
def test_invalid_file_name_is_refused_on_file_name_when_name_is_present_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any, file_name: Any, code: str
) -> None:
    body = {"name": "Chosen", "fileName": file_name, "contentBase64": b64(build_jpeg())}
    response = api.post(UPLOAD, body=body, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("fileName", code)]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22")
def test_valid_name_wins_over_a_path_file_name_and_the_path_is_not_used(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    body = {"name": "Chosen", "fileName": "C:\\photos.v2\\beach.png", "contentBase64": b64(build_jpeg())}
    response = api.post(UPLOAD, body=body, token=admin.token)

    assert response.status == 201
    assert response.json["name"] == "Chosen"
    assert photo_row(settings.db_path, response.json["id"])["name"] == "Chosen"


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize("file_name", ["dir/", "///"], ids=["trailing-slash", "only-separators"])
def test_file_name_with_no_base_name_and_no_name_is_required_on_name_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any, file_name: str
) -> None:
    response = api.post(UPLOAD, body={"fileName": file_name, "contentBase64": b64(build_jpeg())}, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "REQUIRED")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22", "AC-23")
def test_file_name_with_a_lone_surrogate_is_refused_on_file_name_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    raw = ('{"fileName": "\\ud800.png", "contentBase64": "' + b64(build_jpeg()) + '"}').encode("utf-8")
    response = api.post(UPLOAD, raw=raw, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("fileName", "INVALID")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22", "AC-23")
def test_name_with_a_lone_surrogate_is_refused_on_name_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    raw = ('{"name": "\\ud800", "contentBase64": "' + b64(build_jpeg()) + '"}').encode("utf-8")
    response = api.post(UPLOAD, raw=raw, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ('"name": "a\\nb"', "name"),
        ('"name": "Valid", "fileName": "a\\nb.png"', "fileName"),
        ('"fileName": "x\\u0000.png"', "fileName"),
        ('"fileName": "a\\tb.png"', "fileName"),
        ('"name": "a\\u007fb"', "name"),
    ],
    ids=["name-newline", "file-name-newline-with-name", "file-name-nul", "file-name-tab", "name-del"],
)
def test_control_character_in_name_or_file_name_is_refused_on_that_field_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any, fields: str, field: str
) -> None:
    raw = ("{" + fields + ', "contentBase64": "' + b64(build_jpeg()) + '"}').encode("utf-8")
    response = api.post(UPLOAD, raw=raw, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [(field, "INVALID")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22", "AC-23")
def test_null_name_with_a_valid_file_name_is_invalid_on_name_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, settings: Any
) -> None:
    raw = ('{"name": null, "fileName": "good.png", "contentBase64": "' + b64(build_jpeg()) + '"}').encode("utf-8")
    response = api.post(UPLOAD, raw=raw, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    _assert_nothing_stored(settings.db_path, settings.storage_dir)


@pytest.mark.ac("BR-22")
def test_non_ascii_file_name_is_kept_as_the_photo_name(api: ApiClient, admin: FakeAccount, settings: Any) -> None:
    response = api.post(
        UPLOAD, body={"fileName": "\u00c9t\u00e9.png", "contentBase64": b64(build_png())}, token=admin.token
    )

    assert response.status == 201
    assert response.json["name"] == "\u00c9t\u00e9"
    assert photo_row(settings.db_path, response.json["id"])["name"] == "\u00c9t\u00e9"
