"""Photo name rules on PATCH and on file replacement over HTTP: REQ-002 BR-22 (a), (k), (l), (m); AC-23, AC-26.

A refused change leaves the stored row and the stored file unchanged.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.fake_user_service import FakeAccount
from tests.images import build_jpeg, build_png
from tests.support import ApiClient, b64, photo_row, stored_files


def _path(photo: dict[str, Any]) -> str:
    return f"/api/v1/photos/{photo['id']}"


@pytest.mark.ac("AC-26", "BR-22")
def test_patch_name_of_129_characters_is_stored_truncated_to_128(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Before")

    response = api.patch(_path(photo), body={"name": "p" * 129}, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "p" * 128
    assert len(photo_row(settings.db_path, photo["id"])["name"]) == 128


@pytest.mark.ac("AC-26", "BR-22")
def test_replacement_name_of_129_characters_is_stored_truncated_to_128(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Before")

    response = api.put(
        f"{_path(photo)}/file", body={"contentBase64": b64(build_png()), "name": "r" * 129}, token=admin.token
    )

    assert response.status == 200
    assert response.json["name"] == "r" * 128
    assert photo_row(settings.db_path, photo["id"])["name"] == "r" * 128


@pytest.mark.ac("AC-26", "BR-22")
def test_patch_name_with_surrounding_spaces_is_stored_trimmed(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Before")

    response = api.patch(_path(photo), body={"name": " New "}, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "New"
    assert photo_row(settings.db_path, photo["id"])["name"] == "New"


@pytest.mark.ac("AC-23", "BR-22")
def test_replacement_with_a_null_name_is_invalid_on_name_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)

    response = api.put(
        f"{_path(photo)}/file", body={"contentBase64": b64(build_png()), "name": None}, token=admin.token
    )

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == row_before
    assert stored_files(settings.storage_dir) == files_before


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("value", ["\u0007", "New\u0007", "\tNew"], ids=["bell", "bell-after", "tab"])
def test_patch_name_with_a_control_character_is_invalid_on_name_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any, value: str
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])

    response = api.patch(_path(photo), body={"name": value}, token=admin.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == row_before


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("value", ["\u0007", "New\u0007", "\tNew"], ids=["bell", "bell-after", "tab"])
def test_replacement_name_with_a_control_character_is_invalid_on_name_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any, value: str
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)

    response = api.put(
        f"{_path(photo)}/file", body={"contentBase64": b64(build_png()), "name": value}, token=admin.token
    )

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == row_before
    assert stored_files(settings.storage_dir) == files_before


@pytest.mark.ac("AC-26", "BR-22")
def test_patch_name_with_a_leading_no_break_space_keeps_it(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    """Owner decision BR-22 (m), 2026-12-15: only the ordinary space U+0020 is trimmed."""
    photo = make_photo(admin, build_jpeg(), name="Before")

    response = api.patch(_path(photo), body={"name": "\u00a0New"}, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "\u00a0New"
    assert photo_row(settings.db_path, photo["id"])["name"] == "\u00a0New"


@pytest.mark.ac("AC-26", "BR-22", "AC-23")
def test_patch_name_with_a_leading_tab_is_invalid_and_nothing_changes(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Kept")
    row_before = photo_row(settings.db_path, photo["id"])

    response = api.patch(_path(photo), body={"name": "\tNew"}, token=admin.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == row_before


@pytest.mark.ac("AC-26", "BR-22")
def test_patch_name_whose_128th_character_is_a_space_keeps_that_space(
    api: ApiClient, admin: FakeAccount, make_photo: Any, settings: Any
) -> None:
    """Owner decision BR-22 (m), 2026-12-15: the trim is before truncation; no second trim after it."""
    photo = make_photo(admin, build_jpeg(), name="Before")
    name = "a" * 127 + " " + "bcd"

    response = api.patch(_path(photo), body={"name": name}, token=admin.token)

    assert response.status == 200
    assert response.json["name"] == "a" * 127 + " "
    stored = photo_row(settings.db_path, photo["id"])["name"]
    assert len(stored) == 128
    assert stored.endswith(" ")
