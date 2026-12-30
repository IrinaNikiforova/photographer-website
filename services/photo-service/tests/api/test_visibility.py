"""Who sees which photo over HTTP: AC-3, AC-4, AC-5, AC-7, AC-11, AC-18 (REQ-002 BR-3, BR-4, BR-10, BR-12, BR-20)."""

from __future__ import annotations

from typing import Any

import pytest

from app.storage import PhotoFileStore
from tests.fake_user_service import FakeAccount, FakeUserService
from tests.images import build_jpeg, build_png
from tests.support import ApiClient, b64, like_rows, photo_row

LIST = "/api/v1/photos"


def _ids(items: list[dict[str, Any]]) -> set[str]:
    return {item["id"] for item in items}


@pytest.mark.ac("AC-3")
def test_anonymous_caller_gets_401_for_the_list_and_for_a_photo_without_content(
    api: ApiClient, admin: FakeAccount, make_photo: Any, user_service: FakeUserService
) -> None:
    photo = make_photo(admin, build_jpeg())
    calls_before = len(user_service.calls)

    listing = api.get(LIST)
    one = api.get(f"/api/v1/photos/{photo['id']}")
    content = api.get(f"/api/v1/photos/{photo['id']}/content")

    assert [listing.status, one.status, content.status] == [401, 401, 401]
    assert listing.error_code == "AUTHENTICATION_REQUIRED"
    assert b"contentBase64" not in content.raw
    assert len(user_service.calls) == calls_before, "an anonymous request must not call user-service"


@pytest.mark.ac("AC-4")
def test_admin_list_contains_every_photo_the_admin_uploaded_and_no_other_admins_photo(
    api: ApiClient, admin: FakeAccount, other_admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    mine = [make_photo(admin, build_jpeg(), name=f"mine {n}", selected=member) for n in range(3)]
    theirs = make_photo(other_admin, build_jpeg(), name="theirs", selected=member)

    listing = api.get(LIST, token=admin.token)

    assert listing.status == 200
    assert _ids(listing.json["items"]) == {photo["id"] for photo in mine}
    assert theirs["id"] not in _ids(listing.json["items"])
    assert all(item["uploadedByUserId"] == admin.id and "likedByMe" not in item for item in listing.json["items"])


@pytest.mark.ac("AC-5", "BR-6")
def test_user_list_contains_every_photo_selected_to_the_user_and_no_other(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, other_member: FakeAccount, make_photo: Any
) -> None:
    mine = make_photo(admin, build_jpeg(), selected=member)
    make_photo(admin, build_jpeg(), selected=other_member)
    unselected = make_photo(admin, build_jpeg())

    listing = api.get(LIST, token=member.token)

    assert listing.status == 200
    assert _ids(listing.json["items"]) == {mine["id"]}
    assert unselected["id"] not in _ids(listing.json["items"])
    item = listing.json["items"][0]
    assert item["selectedUserId"] == member.id
    assert item["likedByMe"] is False
    assert "uploadedByUserId" not in item and "likeCount" not in item


@pytest.mark.ac("AC-7", "BR-4")
def test_user_who_is_not_selected_cannot_view_the_photo_or_its_content(
    api: ApiClient, admin: FakeAccount, other_member: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    path = f"/api/v1/photos/{photo['id']}"

    view = api.get(path, token=other_member.token)
    content = api.get(f"{path}/content", token=other_member.token)

    assert view.status == 403
    assert view.error_code == "ACCESS_DENIED"
    assert content.status == 403
    assert b"contentBase64" not in content.raw


@pytest.mark.ac("AC-7", "BR-4")
def test_other_admin_cannot_view_a_photo_they_did_not_upload(
    api: ApiClient, admin: FakeAccount, other_admin: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg())
    assert api.get(f"/api/v1/photos/{photo['id']}", token=other_admin.token).status == 403


@pytest.mark.ac("AC-11", "BR-10")
def test_blocked_selected_user_gets_401_for_list_photo_content_and_like(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    user_service: FakeUserService,
    make_photo: Any,
    settings: Any,
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    user_service.set_status(member, "BLOCKED")
    path = f"/api/v1/photos/{photo['id']}"

    responses = [
        api.get(LIST, token=member.token),
        api.get(path, token=member.token),
        api.get(f"{path}/content", token=member.token),
        api.put(f"{path}/likes/me", token=member.token),
    ]

    assert [r.status for r in responses] == [401, 401, 401, 401]
    assert all(r.error_code == "AUTHENTICATION_FAILED" for r in responses)
    assert b"contentBase64" not in responses[2].raw
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-18", "BR-2", "BR-12", "BR-20")
def test_user_token_cannot_read_like_counts_or_change_delete_or_replace_a_photo(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), name="Keep", selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    before = photo_row(settings.db_path, photo["id"])

    responses = [
        api.get(f"{path}/likes", token=member.token),
        api.patch(path, body={"name": "Changed"}, token=member.token),
        api.put(f"{path}/file", body={"contentBase64": "QUJD"}, token=member.token),
        api.delete(path, token=member.token),
    ]

    assert [r.status for r in responses] == [403, 403, 403, 403]
    assert all(r.error_code == "ACCESS_DENIED" for r in responses)
    assert photo_row(settings.db_path, photo["id"]) == before


@pytest.mark.ac("AC-18")
def test_user_token_cannot_read_likes_of_a_photo_it_does_not_own_even_when_unknown(
    api: ApiClient, member: FakeAccount
) -> None:
    response = api.get("/api/v1/photos/00000000-0000-4000-8000-000000000000/likes", token=member.token)
    assert response.status == 403


@pytest.mark.ac("BR-3", "BR-4", "overview 3.5")
@pytest.mark.parametrize(
    ("change", "caller", "expected_status", "expected_code"),
    [
        ("replace", "member", 200, None),
        ("delete", "member", 403, "ACCESS_DENIED"),
        ("delete", "admin", 404, "PHOTO_NOT_FOUND"),
    ],
)
def test_file_removed_after_the_row_was_read_is_answered_from_the_new_state_and_never_500(
    api: ApiClient,
    admin: FakeAccount,
    member: FakeAccount,
    make_photo: Any,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    caller: str,
    expected_status: int,
    expected_code: str | None,
) -> None:
    """A concurrent replace or delete removes the old file between the row read and the file read (no 500)."""
    photo = make_photo(admin, build_jpeg(), selected=member)
    path = f"/api/v1/photos/{photo['id']}"
    token = member.token if caller == "member" else admin.token
    new_file = build_png()
    concurrent: list[int] = []
    original_read = PhotoFileStore.read

    def read_after_a_concurrent_change(self: PhotoFileStore, key: str) -> bytes:
        # Runs once, after the row was read and before the file is read. The other request is served by another
        # server thread; it commits its change and deletes the old file before it returns.
        if not concurrent:
            if change == "replace":
                body = {"contentBase64": b64(new_file)}
                concurrent.append(api.put(f"{path}/file", body=body, token=admin.token).status)
            else:
                concurrent.append(api.delete(path, token=admin.token).status)
        return original_read(self, key)

    monkeypatch.setattr(PhotoFileStore, "read", read_after_a_concurrent_change)

    response = api.get(f"{path}/content", token=token)

    assert concurrent == [200]
    assert response.status == expected_status
    if expected_code is None:
        assert response.json["contentBase64"] == b64(new_file)
        assert response.json["contentType"] == "image/png"
    else:
        assert response.error_code == expected_code
