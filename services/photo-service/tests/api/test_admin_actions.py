"""The ADMIN's actions after upload over HTTP: AC-14, AC-19, AC-20, AC-21, AC-27, AC-28 (REQ-002 BR-12, BR-21 to BR-24).

Owner decision Q9: changing or revoking the selected user, and replacing the file, delete all likes of the photo.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.fake_user_service import FakeAccount
from tests.images import build_jpeg, build_png
from tests.support import ApiClient, b64, body_over_application_limit, like_rows, photo_row, stored_files

LIST = "/api/v1/photos"


def _order(api: ApiClient, token: str) -> list[str]:
    return [item["id"] for item in api.get(LIST, token=token).json["items"]]


@pytest.mark.ac("AC-14", "BR-13", "BR-23")
def test_changing_the_selected_user_moves_the_photo_and_deletes_its_likes(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    other_member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Shared", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    api.put(f"{path}/likes/me", token=member.token)
    order_before = _order(api, admin.token)
    uploaded_at = photo_row(settings.db_path, photo["id"])["uploaded_at"]

    changed = api.patch(path, body={"selectedUserId": other_member.id}, token=admin.token)

    assert changed.status == 200
    assert changed.json["selectedUserId"] == other_member.id
    assert changed.json["likeCount"] == 0
    assert photo_row(settings.db_path, photo["id"])["uploaded_at"] == uploaded_at
    assert api.get(path, token=other_member.token).status == 200
    assert api.get(path, token=member.token).status == 403
    assert api.put(f"{path}/likes/me", token=member.token).status == 403
    assert photo["id"] not in _order(api, member.token)
    assert _order(api, admin.token) == order_before
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-19", "BR-12", "BR-23")
def test_deleting_a_photo_hides_it_from_everyone_and_deletes_its_likes_and_file(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    keep = make_photo(admin, build_jpeg(), name="Keep", selected=member)
    doomed = make_photo(admin, build_jpeg(), name="Doomed", selected=member)
    path = f"/api/v1/photos/{doomed['id']}"
    api.put(f"{path}/likes/me", token=member.token)
    storage_key = photo_row(settings.db_path, doomed["id"])["storage_key"]

    refused = api.delete(path, token=other_admin.token)
    deleted = api.delete(path, token=admin.token)

    assert refused.status == 403
    assert deleted.status == 200
    assert deleted.json == {"id": doomed["id"], "deleted": True}
    assert api.get(path, token=admin.token).error_code == "PHOTO_NOT_FOUND"
    assert api.get(path, token=member.token).status == 403
    assert _order(api, member.token) == [keep["id"]]
    neighbours = api.get(f"/api/v1/photos/{keep['id']}/neighbours", token=member.token).json
    assert neighbours == {"previous": None, "next": None}
    assert like_rows(settings.db_path, doomed["id"]) == []
    assert photo_row(settings.db_path, doomed["id"]) is None
    assert storage_key not in stored_files(settings.storage_dir)
    assert api.delete(path, token=admin.token).status == 404


@pytest.mark.ac("AC-20", "BR-11", "BR-12", "BR-24", "Q9")
def test_replacing_the_file_keeps_the_selection_and_the_place_in_the_order_and_deletes_the_likes(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    first = make_photo(admin, build_jpeg(), name="First", selected=member)
    second = make_photo(admin, build_jpeg(), name="Second", selected=member)
    path = f"/api/v1/photos/{first['id']}"
    api.put(f"{path}/likes/me", token=member.token)
    old_key = photo_row(settings.db_path, first["id"])["storage_key"]
    order_before = _order(api, admin.token)
    new_file = build_png()

    replaced = api.put(f"{path}/file", body={"contentBase64": b64(new_file)}, token=admin.token)

    assert replaced.status == 200
    assert replaced.json["contentType"] == "image/png"
    assert replaced.json["sizeBytes"] == len(new_file)
    assert replaced.json["selectedUserId"] == member.id
    assert replaced.json["name"] == "First"
    assert replaced.json["likeCount"] == 0
    assert api.get(f"{path}/content", token=member.token).json["contentBase64"] == b64(new_file)
    assert old_key not in stored_files(settings.storage_dir)
    assert _order(api, admin.token) == order_before
    assert second["id"] in order_before
    assert like_rows(settings.db_path, first["id"]) == []


@pytest.mark.ac("AC-20", "BR-24")
def test_two_sequential_replacements_leave_one_live_file_and_remove_both_replaced_files(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Twice", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    original_key = photo_row(settings.db_path, photo["id"])["storage_key"]
    first_file = build_png()
    second_file = build_jpeg()

    first = api.put(f"{path}/file", body={"contentBase64": b64(first_file)}, token=admin.token)
    first_key = photo_row(settings.db_path, photo["id"])["storage_key"]
    second = api.put(f"{path}/file", body={"contentBase64": b64(second_file)}, token=admin.token)
    live_key = photo_row(settings.db_path, photo["id"])["storage_key"]

    assert first.status == 200
    assert second.status == 200
    assert len({original_key, first_key, live_key}) == 3
    assert stored_files(settings.storage_dir) == {live_key}
    assert original_key not in stored_files(settings.storage_dir)
    assert first_key not in stored_files(settings.storage_dir)
    assert api.get(f"{path}/content", token=member.token).json["contentBase64"] == b64(second_file)


@pytest.mark.ac("AC-20", "BR-11", "BR-26")
def test_refused_replacement_leaves_the_photo_its_likes_and_its_file_unchanged(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Stable", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    api.put(f"{path}/likes/me", token=member.token)
    before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)

    refused = api.put(f"{path}/file", body={"contentBase64": b64(b"%PDF-1.4 not a photo")}, token=admin.token)

    assert refused.status == 400
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("contentBase64", "UNSUPPORTED_FILE_FORMAT")]
    assert photo_row(settings.db_path, photo["id"]) == before
    assert like_rows(settings.db_path, photo["id"]) == [member.id]
    assert stored_files(settings.storage_dir) == files_before


@pytest.mark.ac("AC-21", "BR-12", "BR-21", "BR-23")
def test_revoking_access_removes_the_photo_from_the_users_list_and_keeps_it_for_the_admin(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Shared", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    api.put(f"{path}/likes/me", token=member.token)

    revoked = api.patch(path, body={"selectedUserId": None}, token=admin.token)

    assert revoked.status == 200
    assert revoked.json["selectedUserId"] is None
    assert api.get(path, token=admin.token).status == 200
    assert api.get(path, token=member.token).status == 403
    assert api.put(f"{path}/likes/me", token=member.token).status == 403
    assert photo["id"] not in _order(api, member.token)
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-27", "BR-13", "BR-23")
def test_removing_the_selected_user_has_the_same_outcome_as_revoking_access(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    api.patch(f"/api/v1/photos/{photo['id']}", body={"selectedUserId": None}, token=admin.token)

    assert api.get(f"/api/v1/photos/{photo['id']}", token=member.token).status == 403
    assert photo["id"] not in _order(api, member.token)
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-28", "BR-22", "BR-24")
def test_replacement_with_a_name_renames_the_photo_and_keeps_its_place_in_the_order(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    first = make_photo(admin, build_jpeg(), name="Old name", selected=member)
    make_photo(admin, build_jpeg(), name="Newer", selected=member)
    order_before = _order(api, admin.token)

    replaced = api.put(
        f"/api/v1/photos/{first['id']}/file",
        body={"contentBase64": b64(build_jpeg()), "name": "Sunrise"},
        token=admin.token,
    )

    assert replaced.status == 200
    assert replaced.json["name"] == "Sunrise"
    assert _order(api, admin.token) == order_before


@pytest.mark.ac("AC-28", "BR-22")
def test_replacement_without_a_name_keeps_the_stored_name(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    """Replacement without `name` keeps the stored name; the name of the new file is never used.

    Owner decision OQ-081 c (2026-12-14), which resolves CONF-2. The assertions compare with the exact stored name
    ("Old name"), so the test also fails if the behaviour changes to any other name, including one taken from the
    new file.
    """
    photo = make_photo(admin, build_jpeg(), name="Old name", selected=member)

    replaced = api.put(
        f"/api/v1/photos/{photo['id']}/file", body={"contentBase64": b64(build_png())}, token=admin.token
    )

    assert replaced.status == 200
    assert replaced.json["name"] == "Old name"
    assert photo_row(settings.db_path, photo["id"])["name"] == "Old name"


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("name", ["", "   "])
def test_replacement_with_an_empty_or_blank_name_is_refused_as_invalid_and_changes_nothing(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any, name: str
) -> None:
    """An empty or whitespace-only name on replacement is INVALID on name (owner decision, 2026-12-15).

    The refused request leaves the row, the stored file and its content unchanged.
    """
    photo = make_photo(admin, build_jpeg(), name="Kept", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    before = photo_row(settings.db_path, photo["id"])
    files_before = stored_files(settings.storage_dir)
    content_before = api.get(f"{path}/content", token=member.token).json["contentBase64"]

    refused = api.put(f"{path}/file", body={"contentBase64": b64(build_png()), "name": name}, token=admin.token)

    assert refused.status == 400
    assert refused.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == before
    assert stored_files(settings.storage_dir) == files_before
    assert api.get(f"{path}/content", token=member.token).json["contentBase64"] == content_before


@pytest.mark.ac("AC-14", "BR-12")
def test_name_can_be_changed_without_touching_the_selection_or_the_likes(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Before", selected=member)
    api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    renamed = api.patch(f"/api/v1/photos/{photo['id']}", body={"name": "After"}, token=admin.token)

    assert renamed.status == 200
    assert renamed.json["name"] == "After"
    assert renamed.json["selectedUserId"] == member.id
    assert renamed.json["likeCount"] == 1
    assert like_rows(settings.db_path, photo["id"]) == [member.id]


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("name", ["", "   "])
def test_patch_with_an_empty_or_blank_name_is_refused_as_invalid_and_changes_nothing(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any, name: str
) -> None:
    """An empty or whitespace-only name on PATCH is INVALID on name, not REQUIRED (owner decision, 2026-12-15)."""
    photo = make_photo(admin, build_jpeg(), name="Before", selected=member)
    before = photo_row(settings.db_path, photo["id"])

    refused = api.patch(f"/api/v1/photos/{photo['id']}", body={"name": name}, token=admin.token)

    assert refused.status == 400
    assert refused.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == before


@pytest.mark.ac("AC-23", "BR-22")
def test_patch_with_a_null_name_is_refused_as_invalid_and_changes_nothing(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    """A null name on PATCH is INVALID on name (owner decision, already in force)."""
    photo = make_photo(admin, build_jpeg(), name="Before", selected=member)
    before = photo_row(settings.db_path, photo["id"])

    refused = api.patch(f"/api/v1/photos/{photo['id']}", body={"name": None}, token=admin.token)

    assert refused.status == 400
    assert refused.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("name", "INVALID")]
    assert photo_row(settings.db_path, photo["id"]) == before


@pytest.mark.ac("AC-14")
def test_setting_the_same_selected_user_again_changes_nothing_and_keeps_the_likes(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    api.patch(f"/api/v1/photos/{photo['id']}", body={"selectedUserId": member.id}, token=admin.token)

    assert like_rows(settings.db_path, photo["id"]) == [member.id]


@pytest.mark.ac("AC-14", "AC-20", "BR-12")
@pytest.mark.parametrize(("method", "suffix"), [("PATCH", ""), ("PUT", "/file")])
def test_non_owner_admin_gets_403_before_an_oversized_body_is_read(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    method: str,
    suffix: str,
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Owned", selected=member)
    path = f"/api/v1/photos/{photo['id']}{suffix}"

    refused = api.call(method, path, raw=body_over_application_limit(), token=other_admin.token)

    assert refused.status == 403
    assert refused.error_code == "ACCESS_DENIED"
    assert api.get(f"/api/v1/photos/{photo['id']}", token=admin.token).json["name"] == "Owned"


@pytest.mark.ac("AC-13", "BR-13", "BR-14")
def test_blocked_user_cannot_be_selected_through_patch_and_the_photo_is_unchanged(
    api: ApiClient,
    admin: FakeAccount,
    other_member: FakeAccount,
    member: FakeAccount,
    user_service: Any,
    make_photo: Any,
) -> None:
    """A BLOCKED USER target is refused with NOT_SELECTABLE on PATCH; the current selection and likes stay."""
    photo = make_photo(admin, build_jpeg(), selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    user_service.set_status(other_member, "BLOCKED")

    refused = api.patch(path, body={"selectedUserId": other_member.id}, token=admin.token)

    assert refused.status == 400
    assert refused.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in refused.error_details] == [("selectedUserId", "NOT_SELECTABLE")]
    assert user_service.paths_called(f"/api/v1/users/{other_member.id}") == 1
    assert api.get(path, token=admin.token).json["selectedUserId"] == member.id


@pytest.mark.ac("AC-14")
def test_selecting_a_user_who_is_an_admin_or_blocked_through_patch_is_refused(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    user_service: Any,
    make_photo: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    user_service.set_status(member, "BLOCKED")

    as_admin = api.patch(path, body={"selectedUserId": other_admin.id}, token=admin.token)
    as_blocked = api.patch(path, body={"selectedUserId": member.id}, token=admin.token)

    assert [as_admin.status, as_blocked.status] == [400, 400]
    assert as_admin.error_details[0]["code"] == "NOT_SELECTABLE"
    assert as_blocked.error_details[0]["code"] == "NOT_SELECTABLE"
    assert api.get(path, token=admin.token).json["selectedUserId"] == member.id
