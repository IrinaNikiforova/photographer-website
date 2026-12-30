"""Paging and one-at-a-time viewing over HTTP: AC-6, AC-15, AC-16 (REQ-002 BR-15, BR-16, BR-17)."""

from __future__ import annotations

from typing import Any

import pytest

from tests.fake_user_service import FakeAccount
from tests.images import build_jpeg
from tests.support import ApiClient

LIST = "/api/v1/photos"


@pytest.mark.ac("AC-15", "BR-15", "BR-16")
def test_list_returns_ten_per_page_newest_first_and_the_last_page_has_no_cursor(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    uploaded = [make_photo(admin, build_jpeg(), name=f"photo {n}", selected=member)["id"] for n in range(25)]
    expected_order = list(reversed(uploaded))

    first = api.get(LIST, token=member.token).json
    second = api.get(f"{LIST}?cursor={first['nextCursor']}", token=member.token).json
    third = api.get(f"{LIST}?cursor={second['nextCursor']}", token=member.token).json

    assert [len(page["items"]) for page in (first, second, third)] == [10, 10, 5]
    assert first["nextCursor"] is not None
    assert second["nextCursor"] is not None
    assert third["nextCursor"] is None
    returned = [item["id"] for page in (first, second, third) for item in page["items"]]
    assert returned == expected_order


@pytest.mark.ac("AC-15", "BR-15")
def test_photos_uploaded_after_a_page_was_read_do_not_shift_the_next_page(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    uploaded = [make_photo(admin, build_jpeg(), selected=member)["id"] for _ in range(12)]
    first = api.get(LIST, token=member.token).json
    make_photo(admin, build_jpeg(), selected=member)

    second = api.get(f"{LIST}?cursor={first['nextCursor']}", token=member.token).json

    assert [item["id"] for item in second["items"]] == list(reversed(uploaded))[10:]
    assert second["nextCursor"] is None


@pytest.mark.ac("AC-15")
def test_a_malformed_cursor_is_refused_with_400_on_cursor(api: ApiClient, member: FakeAccount) -> None:
    response = api.get(f"{LIST}?cursor=not-a-cursor!", token=member.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("cursor", "INVALID")]


@pytest.mark.ac("AC-6", "BR-7", "BR-15")
def test_next_and_previous_follow_the_newest_first_order_of_the_callers_photos(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, other_member: FakeAccount, make_photo: Any
) -> None:
    oldest = make_photo(admin, build_jpeg(), name="oldest", selected=member)
    middle = make_photo(admin, build_jpeg(), name="middle", selected=member)
    make_photo(admin, build_jpeg(), name="not mine", selected=other_member)
    newest = make_photo(admin, build_jpeg(), name="newest", selected=member)

    view = api.get(f"/api/v1/photos/{middle['id']}/neighbours", token=member.token)

    assert view.status == 200
    assert view.json["previous"]["id"] == newest["id"]
    assert view.json["next"]["id"] == oldest["id"]
    assert view.json["previous"]["likedByMe"] is False


@pytest.mark.ac("AC-16", "BR-17")
def test_no_photo_before_the_first_or_after_the_last_one_and_no_wrap_around(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    oldest = make_photo(admin, build_jpeg(), selected=member)
    newest = make_photo(admin, build_jpeg(), selected=member)

    first_view = api.get(f"/api/v1/photos/{newest['id']}/neighbours", token=member.token).json
    last_view = api.get(f"/api/v1/photos/{oldest['id']}/neighbours", token=member.token).json

    assert first_view["previous"] is None
    assert first_view["next"]["id"] == oldest["id"]
    assert last_view["previous"]["id"] == newest["id"]
    assert last_view["next"] is None


@pytest.mark.ac("AC-16")
def test_a_single_photo_has_no_neighbours(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    only = make_photo(admin, build_jpeg(), selected=member)
    body = api.get(f"/api/v1/photos/{only['id']}/neighbours", token=member.token).json
    assert body == {"previous": None, "next": None}
