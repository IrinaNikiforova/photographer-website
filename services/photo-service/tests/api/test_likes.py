"""Likes over HTTP: AC-7, AC-8, AC-9, AC-10, AC-17 (REQ-002 BR-9, BR-18 to BR-20)."""

from __future__ import annotations

from typing import Any

import pytest

from tests.fake_user_service import FakeAccount
from tests.images import build_jpeg
from tests.support import ApiClient, like_rows


@pytest.mark.ac("AC-8", "BR-9")
def test_selected_user_likes_a_photo_and_the_response_confirms_it(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)

    response = api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    assert response.status == 201
    assert response.json == {"photoId": photo["id"], "liked": True}
    assert like_rows(settings.db_path, photo["id"]) == [member.id]
    view = api.get(f"/api/v1/photos/{photo['id']}", token=member.token).json
    assert view["likedByMe"] is True


@pytest.mark.ac("AC-9", "BR-18")
def test_liking_a_photo_twice_records_one_like(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    first = api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    second = api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    assert first.status == 201
    assert second.status == 200
    assert second.json == {"photoId": photo["id"], "liked": True}
    assert like_rows(settings.db_path, photo["id"]) == [member.id]


@pytest.mark.ac("AC-10", "BR-19")
def test_removing_a_like_reduces_the_count_and_removing_it_again_is_harmless(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)
    assert api.get(f"/api/v1/photos/{photo['id']}/likes", token=admin.token).json["likeCount"] == 1

    removed = api.delete(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)
    again = api.delete(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    assert removed.status == 200
    assert removed.json == {"photoId": photo["id"], "liked": False}
    assert again.status == 200
    assert like_rows(settings.db_path, photo["id"]) == []
    assert api.get(f"/api/v1/photos/{photo['id']}/likes", token=admin.token).json["likeCount"] == 0


@pytest.mark.ac("AC-7", "BR-9")
def test_user_who_is_not_selected_cannot_like_and_no_like_is_recorded(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, other_member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)

    response = api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=other_member.token)

    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-7")
def test_admin_cannot_like_a_photo_and_the_removal_is_refused_the_same_way(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    path = f"/api/v1/photos/{photo['id']}/likes/me"

    assert api.put(path, token=admin.token).status == 403
    assert api.delete(path, token=admin.token).status == 403
    assert like_rows(settings.db_path, photo["id"]) == []


@pytest.mark.ac("AC-17", "BR-20")
def test_admin_sees_the_like_count_of_a_photo(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, other_member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    api.put(f"/api/v1/photos/{photo['id']}/likes/me", token=member.token)

    response = api.get(f"/api/v1/photos/{photo['id']}/likes", token=admin.token)

    assert response.status == 200
    assert response.json == {"photoId": photo["id"], "likeCount": 1}


@pytest.mark.ac("AC-17", "BR-20")
def test_admin_sees_names_of_its_own_photos_that_a_user_liked_and_nothing_else(
    api: ApiClient,
    admin: FakeAccount,
    other_admin: FakeAccount,
    member: FakeAccount,
    other_member: FakeAccount,
    make_photo: Any,
) -> None:
    liked = make_photo(admin, build_jpeg(), name="Liked by member", selected=member)
    make_photo(admin, build_jpeg(), name="Not liked", selected=member)
    other_admins = make_photo(other_admin, build_jpeg(), name="Other admin", selected=member)
    api.put(f"/api/v1/photos/{liked['id']}/likes/me", token=member.token)
    api.put(f"/api/v1/photos/{other_admins['id']}/likes/me", token=member.token)

    response = api.get(f"/api/v1/photo-likes?userId={member.id}", token=admin.token)

    assert response.status == 200
    assert response.json == {
        "items": [{"photoId": liked["id"], "name": "Liked by member"}],
        "nextCursor": None,
    }


@pytest.mark.ac("AC-17")
def test_user_cannot_read_like_counts_or_the_liked_photo_list(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    make_photo(admin, build_jpeg(), selected=member)
    response = api.get(f"/api/v1/photo-likes?userId={member.id}", token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
