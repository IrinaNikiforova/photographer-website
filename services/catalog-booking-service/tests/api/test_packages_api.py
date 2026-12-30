"""API tests for packages (REQ-003 BR-1 to BR-14, BR-19, BR-8; AC-1 to AC-6, AC-10, AC-11, AC-13 to AC-19, AC-25,
AC-31 to AC-34, AC-44). Each test drives the real routes, the SQLite file of the test and the fake user-service.
"""

from __future__ import annotations

import base64
import itertools
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from flask.testing import FlaskClient

from tests.support import Actor, FakeUserDirectory, detail_codes, error_code, package_body, tax_keys


def _create(client: FlaskClient, admin: Actor, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/v1/packages", json=package_body(**overrides), headers=admin.headers)
    assert response.status_code == 201, response.get_json()
    body: dict[str, Any] = response.get_json()
    return body


def _refused(client: FlaskClient, admin: Actor, body: dict[str, Any]) -> Any:
    response = client.post("/api/v1/packages", json=body, headers=admin.headers)
    assert response.status_code == 400, response.get_json()
    return response


@pytest.mark.ac("AC-1", "BR-1", "BR-2")
def test_admin_creates_a_package_with_the_entered_values(client: FlaskClient, admin: Actor) -> None:
    response = client.post(
        "/api/v1/packages",
        json=package_body(
            name="Family portrait",
            description="One hour, up to six people.",
            priceCad="129.5",
            discount={"type": "PERCENT", "value": "10"},
            durationHours=0,
            durationMinutes=45,
            peopleMin=2,
            peopleMax=6,
            state="DRAFT",
        ),
        headers=admin.headers,
    )
    assert response.status_code == 201
    created = response.get_json()
    assert created["name"] == "Family portrait"
    assert created["priceCad"] == "129.5"
    assert created["discount"] == {"type": "PERCENT", "value": "10"}
    assert (created["durationHours"], created["durationMinutes"]) == (0, 45)
    assert (created["peopleMin"], created["peopleMax"]) == (2, 6)
    assert created["state"] == "DRAFT"
    fetched = client.get(f"/api/v1/packages/{created['id']}", headers=admin.headers).get_json()
    assert fetched == created


@pytest.mark.ac("AC-2", "BR-3")
def test_name_of_128_characters_is_created_and_129_is_refused(client: FlaskClient, admin: Actor) -> None:
    assert _create(client, admin, name="N" * 128)["name"] == "N" * 128
    response = _refused(client, admin, package_body(name="N" * 129))
    assert response.get_json()["error"]["code"] == "VALIDATION_FAILED"
    stored = client.get("/api/v1/packages", headers=admin.headers).get_json()["items"]
    assert [len(item["name"]) for item in stored] == [128]


@pytest.mark.ac("AC-3", "BR-4")
def test_description_of_500_characters_is_created_and_501_is_refused(client: FlaskClient, admin: Actor) -> None:
    assert len(_create(client, admin, description="D" * 500)["description"]) == 500
    _refused(client, admin, package_body(description="D" * 501))


@pytest.mark.ac("AC-4", "BR-5")
@pytest.mark.parametrize("field", ["name", "description", "priceCad", "durationHours", "durationMinutes"])
def test_missing_required_field_is_refused_and_nothing_is_stored(client: FlaskClient, admin: Actor, field: str) -> None:
    body = package_body()
    del body[field]
    response = _refused(client, admin, body)
    assert {"field": field, "code": "REQUIRED"} in [
        {"field": item["field"], "code": item["code"]} for item in response.get_json()["error"]["details"]
    ]
    assert client.get("/api/v1/packages", headers=admin.headers).get_json()["items"] == []


@pytest.mark.ac("AC-5", "BR-6")
def test_user_cannot_create_a_package(client: FlaskClient, user: Actor) -> None:
    response = client.post("/api/v1/packages", json=package_body(), headers=user.headers)
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "ACCESS_DENIED"


@pytest.mark.ac("AC-6", "BR-8", "BR-19")
def test_user_lists_published_packages_and_admin_lists_drafts_too(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    published = _create(client, admin, name="Published one", state="PUBLISHED")
    draft = _create(client, admin, name="Draft one", state="DRAFT")
    user_ids = [item["id"] for item in client.get("/api/v1/packages", headers=user.headers).get_json()["items"]]
    admin_ids = [item["id"] for item in client.get("/api/v1/packages", headers=admin.headers).get_json()["items"]]
    assert user_ids == [published["id"]]
    assert sorted(admin_ids) == sorted([published["id"], draft["id"]])
    shown = client.get("/api/v1/packages", headers=user.headers).get_json()["items"][0]
    assert {"name", "description", "priceCad", "durationHours", "durationMinutes"} <= set(shown)


@pytest.mark.ac("AC-16", "BR-8")
def test_anonymous_caller_lists_only_published_packages_without_user_service(
    client: FlaskClient, admin: Actor, directory: FakeUserDirectory
) -> None:
    published = _create(client, admin, name="Visible", state="PUBLISHED")
    _create(client, admin, name="Hidden", state="DRAFT")
    calls_before = len(directory.me_calls)
    response = client.get("/api/v1/packages")
    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()["items"]] == [published["id"]]
    assert response.get_json()["nextCursor"] is None
    assert len(directory.me_calls) == calls_before  # no token, so user-service is not called


# Paging (owner decision of 2026-12-10, OQ-130; contract 1.0.1): 10 packages per page, newest first (createdAt
# descending, then id descending), keyset cursor. Every package write takes the next second of a fake clock, so the
# creation order is exact and the expected pages can be written out.


@pytest.fixture(autouse=True)
def _ticking_package_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each package write gets the next second, so createdAt order is the creation order (tests only)."""
    base = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)
    ticks = itertools.count()
    monkeypatch.setattr("app.packages.utc_now", lambda: base + timedelta(seconds=next(ticks)))


def _page(client: FlaskClient, actor: Actor | None = None, cursor: str | None = None) -> dict[str, Any]:
    query: dict[str, str] = {} if cursor is None else {"cursor": cursor}
    headers = {} if actor is None else actor.headers
    response = client.get("/api/v1/packages", query_string=query, headers=headers)
    assert response.status_code == 200, response.get_json()
    body: dict[str, Any] = response.get_json()
    return body


def _names(page: dict[str, Any]) -> list[str]:
    return [item["name"] for item in page["items"]]


def _create_named(client: FlaskClient, admin: Actor, names: list[str], state: str = "PUBLISHED") -> list[str]:
    """Create packages in the given order; returns their IDs in the same order."""
    return [_create(client, admin, name=name, state=state)["id"] for name in names]


PAGE_NAMES = [f"Package {index:02d}" for index in range(11)]  # created in this order: "Package 00" first
NEWEST_FIRST = list(reversed(PAGE_NAMES))  # "Package 10" first


@pytest.mark.ac("AC-6", "BR-8")
def test_first_page_holds_the_ten_newest_packages_and_a_cursor(client: FlaskClient, admin: Actor) -> None:
    _create_named(client, admin, PAGE_NAMES)
    first = _page(client)
    assert _names(first) == NEWEST_FIRST[:10]
    assert first["nextCursor"] is not None


@pytest.mark.ac("AC-6", "BR-8")
def test_second_page_holds_the_oldest_package_and_no_cursor(client: FlaskClient, admin: Actor) -> None:
    _create_named(client, admin, PAGE_NAMES)
    first = _page(client)
    second = _page(client, cursor=first["nextCursor"])
    assert _names(second) == ["Package 00"]
    assert second["nextCursor"] is None


@pytest.mark.ac("AC-6", "BR-8")
def test_exactly_ten_packages_is_one_last_page_with_no_cursor(client: FlaskClient, admin: Actor) -> None:
    _create_named(client, admin, PAGE_NAMES[:10])
    only = _page(client)
    assert len(only["items"]) == 10
    assert only["nextCursor"] is None


@pytest.mark.ac("AC-6", "BR-8")
def test_packages_created_in_the_same_instant_are_each_listed_once(
    client: FlaskClient, admin: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Same createdAt for all eleven: the id tie-breaker alone must give a complete, duplicate-free listing.
    same_instant = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)
    monkeypatch.setattr("app.packages.utc_now", lambda: same_instant)
    ids = set(_create_named(client, admin, [f"Same instant {index}" for index in range(11)]))
    first = _page(client)
    second = _page(client, cursor=first["nextCursor"])
    listed = [item["id"] for item in first["items"] + second["items"]]
    assert len(listed) == 11
    assert set(listed) == ids
    assert second["nextCursor"] is None


@pytest.mark.ac("AC-6", "BR-8")
def test_package_created_after_the_first_page_does_not_repeat_or_skip_items(client: FlaskClient, admin: Actor) -> None:
    _create_named(client, admin, PAGE_NAMES)
    first = _page(client)
    _create_named(client, admin, ["Newest package"])  # newer than the cursor, so it is not on page two
    second = _page(client, cursor=first["nextCursor"])
    assert _names(second) == ["Package 00"]
    assert second["nextCursor"] is None


@pytest.mark.ac("AC-6", "BR-8", "BR-19")
def test_draft_hidden_from_a_user_is_not_on_any_page_and_admin_pages_include_it(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    _create_named(client, admin, PAGE_NAMES[:6])
    _create_named(client, admin, ["Package 05 draft"], state="DRAFT")  # created between Package 05 and Package 06
    _create_named(client, admin, PAGE_NAMES[6:])

    user_first = _page(client, user)
    user_second = _page(client, user, cursor=user_first["nextCursor"])
    assert _names(user_first) == NEWEST_FIRST[:10]
    assert _names(user_second) == ["Package 00"]
    assert user_second["nextCursor"] is None

    admin_first = _page(client, admin)
    admin_second = _page(client, admin, cursor=admin_first["nextCursor"])
    assert _names(admin_first) == [
        "Package 10",
        "Package 09",
        "Package 08",
        "Package 07",
        "Package 06",
        "Package 05 draft",
        "Package 05",
        "Package 04",
        "Package 03",
        "Package 02",
    ]
    assert _names(admin_second) == ["Package 01", "Package 00"]
    assert admin_second["nextCursor"] is None


@pytest.mark.ac("AC-6", "BR-8")
def test_page_size_is_fixed_at_ten_and_a_limit_parameter_is_ignored(client: FlaskClient, admin: Actor) -> None:
    _create_named(client, admin, PAGE_NAMES)
    assert len(_page(client)["items"]) == 10
    assert len(client.get("/api/v1/packages?limit=2").get_json()["items"]) == 10


VALID_CREATED_AT = "2027-01-01T12:00:00Z"
VALID_PACKAGE_ID = "3f0c6a52-7d1e-4b8a-9c2f-111122223333"


def _cursor_of(payload: str) -> str:
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")


@pytest.mark.ac("AC-6")
@pytest.mark.parametrize(
    "cursor",
    [
        "!!!",
        _cursor_of("not json"),
        _cursor_of('["only one part"]'),
        _cursor_of(f'[1, "{VALID_PACKAGE_ID}"]'),
        _cursor_of(f'["{VALID_CREATED_AT}", "not-a-uuid"]'),
        _cursor_of(f'["yesterday", "{VALID_PACKAGE_ID}"]'),
        # Parses as a time, but is not the form the service writes (no zero padding), so it is refused.
        _cursor_of(f'["2027-1-1T12:00:00Z", "{VALID_PACKAGE_ID}"]'),
        "A" * 201,
    ],
    ids=[
        "not-base64",
        "not-json",
        "one-part",
        "created-at-not-text",
        "id-not-uuid",
        "created-at-not-a-time",
        "created-at-not-padded",
        "too-long",
    ],
)
def test_invalid_cursor_is_400_on_field_cursor(client: FlaskClient, cursor: str) -> None:
    response = client.get("/api/v1/packages", query_string={"cursor": cursor})
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_FAILED"
    assert detail_codes(response) == [("cursor", "INVALID")]


def _decode_cursor(cursor: str) -> tuple[str, str]:
    padded = cursor + "=" * (-len(cursor) % 4)
    created_at, package_id = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    return str(created_at), str(package_id)


@pytest.mark.ac("AC-6", "BR-8")
def test_cursor_with_an_uppercase_id_gives_the_same_next_page(
    client: FlaskClient, admin: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Same createdAt for all eleven, so the id comparison decides the page boundary. The uppercase form of the
    # boundary id is read as the canonical id, and the next page holds exactly the one package not on page one.
    same_instant = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)
    monkeypatch.setattr("app.packages.utc_now", lambda: same_instant)
    ids = set(_create_named(client, admin, [f"Same instant {index}" for index in range(11)]))
    first = _page(client)
    created_at, boundary_id = _decode_cursor(first["nextCursor"])
    uppercase_cursor = _cursor_of(f'["{created_at}", "{boundary_id.upper()}"]')
    second = _page(client, cursor=uppercase_cursor)
    listed_first = {item["id"] for item in first["items"]}
    (missing,) = ids - listed_first
    assert [item["id"] for item in second["items"]] == [missing]
    assert second["nextCursor"] is None


@pytest.mark.ac("AC-10", "BR-12")
def test_fixed_discount_greater_than_price_is_refused_and_equal_is_accepted(client: FlaskClient, admin: Actor) -> None:
    _refused(client, admin, package_body(priceCad="50", discount={"type": "FIXED", "value": "50.0001"}))
    created = _create(client, admin, priceCad="50", discount={"type": "FIXED", "value": "50"})
    assert created["discount"] == {"type": "FIXED", "value": "50"}


@pytest.mark.ac("AC-11", "BR-11")
def test_editing_or_deleting_a_published_package_leaves_its_bookings_unchanged(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    package = _create(client, admin, name="Original name", priceCad="80", state="PUBLISHED")
    booking = client.post(
        "/api/v1/bookings",
        json={"startsAt": "2027-01-18T13:00:00Z", "numberOfPeople": 2, "packageId": package["id"]},
        headers=user.headers,
    ).get_json()
    updated = client.patch(
        f"/api/v1/packages/{package['id']}", json={"name": "New name", "priceCad": "99"}, headers=admin.headers
    )
    assert updated.status_code == 200
    assert updated.get_json()["name"] == "New name"
    assert client.delete(f"/api/v1/packages/{package['id']}", headers=admin.headers).status_code == 200
    assert client.get(f"/api/v1/packages/{package['id']}", headers=admin.headers).status_code == 404
    kept = client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()
    assert kept["package"]["name"] == "Original name"
    assert kept["package"]["priceCad"] == "80"
    # Owner decision of 2026-12-10 (OQ-127): deleting the package keeps the booking's packageId.
    assert kept["packageId"] == package["id"]


@pytest.mark.ac("AC-13", "BR-3")
def test_name_is_stored_trimmed(client: FlaskClient, admin: Actor) -> None:
    assert _create(client, admin, name=" Yoga session ")["name"] == "Yoga session"


@pytest.mark.ac("AC-2", "BR-3")
def test_name_of_128_characters_with_padding_spaces_is_created_after_trimming(
    client: FlaskClient, admin: Actor
) -> None:
    assert _create(client, admin, name="  " + "N" * 128 + "  ")["name"] == "N" * 128


@pytest.mark.ac("AC-2", "BR-3")
def test_name_of_129_characters_after_trimming_is_refused_as_too_long(client: FlaskClient, admin: Actor) -> None:
    response = _refused(client, admin, package_body(name="  " + "N" * 129 + "  "))
    assert ("name", "TOO_LONG") in detail_codes(response)


@pytest.mark.ac("AC-13", "BR-3")
def test_long_padding_is_trimmed_before_the_raw_size_guard(client: FlaskClient, admin: Actor) -> None:
    assert _create(client, admin, name=" " * 2100 + "Yoga session")["name"] == "Yoga session"


@pytest.mark.ac("AC-2", "BR-3")
def test_raw_name_beyond_the_size_guard_is_refused_as_too_long(client: FlaskClient, admin: Actor) -> None:
    response = _refused(client, admin, package_body(name=" " * 4096 + "Yoga"))
    assert ("name", "TOO_LONG") in detail_codes(response)


@pytest.mark.ac("AC-19", "BR-12")
def test_package_json_has_no_tax_keys_and_the_price_is_the_stored_price(
    client: FlaskClient, admin: Actor, user: Actor, db_path: Path
) -> None:
    created = _create(client, admin, priceCad="10.1234", state="PUBLISHED")
    fetched = client.get(f"/api/v1/packages/{created['id']}", headers=user.headers).get_json()
    listed = client.get("/api/v1/packages", headers=user.headers).get_json()["items"][0]
    for body in (created, fetched, listed):
        assert tax_keys(body) == []
        assert body["priceCad"] == "10.1234"
    with closing(sqlite3.connect(db_path)) as connection:
        row = connection.execute("SELECT price_units FROM packages WHERE id = ?", (created["id"],)).fetchone()
    assert row == (101234,)  # ten-thousandths of a dollar; equals priceCad with no tax added


@pytest.mark.ac("AC-14", "BR-5")
def test_package_without_people_and_discount_is_created(client: FlaskClient, admin: Actor) -> None:
    created = _create(client, admin)
    assert created["peopleMin"] is None
    assert created["peopleMax"] is None
    assert created["discount"] is None


@pytest.mark.ac("AC-15", "BR-12")
@pytest.mark.parametrize(("value", "status"), [("0", 201), ("100", 201), ("101", 400), ("-1", 400)])
def test_percent_discount_bounds(client: FlaskClient, admin: Actor, value: str, status: int) -> None:
    body = package_body(discount={"type": "PERCENT", "value": value})
    response = client.post("/api/v1/packages", json=body, headers=admin.headers)
    assert response.status_code == status


@pytest.mark.ac("AC-17", "BR-12")
@pytest.mark.parametrize(
    ("hours", "minutes", "status"),
    [(1, 0, 201), (0, 1, 201), (1, 1, 400), (24, 0, 400), (0, 0, 400)],
)
def test_duration_limits(client: FlaskClient, admin: Actor, hours: int, minutes: int, status: int) -> None:
    response = client.post(
        "/api/v1/packages",
        json=package_body(durationHours=hours, durationMinutes=minutes),
        headers=admin.headers,
    )
    assert response.status_code == status


@pytest.mark.ac("AC-18", "BR-12")
def test_non_integer_people_count_is_refused(client: FlaskClient, admin: Actor) -> None:
    _refused(client, admin, package_body(peopleMin=2.5, peopleMax=4))


@pytest.mark.ac("AC-19", "BR-12")
@pytest.mark.parametrize(("price", "status"), [("10.1234", 201), ("0", 201), ("10.12345", 400), ("-0.01", 400)])
def test_price_rules(client: FlaskClient, admin: Actor, price: str, status: int) -> None:
    response = client.post("/api/v1/packages", json=package_body(priceCad=price), headers=admin.headers)
    assert response.status_code == status


@pytest.mark.ac("AC-25", "BR-6")
def test_user_cannot_edit_or_delete_a_package(client: FlaskClient, admin: Actor, user: Actor) -> None:
    package = _create(client, admin, name="Keep me", state="PUBLISHED")
    edit = client.patch(f"/api/v1/packages/{package['id']}", json={"name": "Changed"}, headers=user.headers)
    delete = client.delete(f"/api/v1/packages/{package['id']}", headers=user.headers)
    assert edit.status_code == 403
    assert delete.status_code == 403
    assert client.get(f"/api/v1/packages/{package['id']}", headers=admin.headers).get_json()["name"] == "Keep me"


@pytest.mark.ac("AC-31", "BR-8", "BR-9")
def test_blocked_user_with_a_token_gets_401_for_package_list(
    client: FlaskClient, admin: Actor, user: Actor, directory: FakeUserDirectory
) -> None:
    _create(client, admin, state="PUBLISHED")
    directory.block(user)
    response = client.get("/api/v1/packages", headers=user.headers)
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "AUTHENTICATION_FAILED"
    assert "items" not in response.get_json()


@pytest.mark.ac("AC-32", "BR-13")
def test_description_with_a_line_break_is_refused(client: FlaskClient, admin: Actor) -> None:
    response = _refused(client, admin, package_body(description="Line one\nLine two"))
    assert response.get_json()["error"]["details"][0]["field"] == "description"


@pytest.mark.ac("AC-33", "BR-3", "BR-5")
def test_name_of_only_spaces_is_refused(client: FlaskClient, admin: Actor) -> None:
    _refused(client, admin, package_body(name="    "))


@pytest.mark.ac("AC-34", "BR-19")
def test_admin_publishes_and_unpublishes_a_package(client: FlaskClient, admin: Actor, user: Actor) -> None:
    package = _create(client, admin, state="DRAFT")
    anonymous_before = client.get("/api/v1/packages").get_json()["items"]
    assert anonymous_before == []

    published = client.patch(f"/api/v1/packages/{package['id']}", json={"state": "PUBLISHED"}, headers=admin.headers)
    assert published.get_json()["state"] == "PUBLISHED"
    assert [item["id"] for item in client.get("/api/v1/packages").get_json()["items"]] == [package["id"]]
    assert [item["id"] for item in client.get("/api/v1/packages", headers=user.headers).get_json()["items"]] == [
        package["id"]
    ]

    unpublished = client.patch(f"/api/v1/packages/{package['id']}", json={"state": "DRAFT"}, headers=admin.headers)
    assert unpublished.get_json()["state"] == "DRAFT"
    assert client.get("/api/v1/packages").get_json()["items"] == []
    assert client.get(f"/api/v1/packages/{package['id']}", headers=user.headers).status_code == 404


@pytest.mark.ac("AC-44", "BR-19", "BR-6")
def test_user_cannot_publish_or_unpublish(client: FlaskClient, admin: Actor, user: Actor) -> None:
    draft = _create(client, admin, state="DRAFT")
    published = _create(client, admin, state="PUBLISHED")
    publish = client.patch(f"/api/v1/packages/{draft['id']}", json={"state": "PUBLISHED"}, headers=user.headers)
    unpublish = client.patch(f"/api/v1/packages/{published['id']}", json={"state": "DRAFT"}, headers=user.headers)
    assert publish.status_code == 403
    assert unpublish.status_code == 403
    assert client.get(f"/api/v1/packages/{draft['id']}", headers=admin.headers).get_json()["state"] == "DRAFT"
    assert client.get(f"/api/v1/packages/{published['id']}", headers=admin.headers).get_json()["state"] == "PUBLISHED"


@pytest.mark.ac("BR-6")
def test_empty_update_is_refused_with_no_updatable_field(client: FlaskClient, admin: Actor) -> None:
    package = _create(client, admin)
    response = client.patch(f"/api/v1/packages/{package['id']}", json={"unknown": 1}, headers=admin.headers)
    assert response.status_code == 400
    assert response.get_json()["error"]["details"] == [
        {"field": "body", "code": "NO_UPDATABLE_FIELD", "message": "At least one updatable field is required."}
    ]


@pytest.mark.ac("BR-12")
def test_update_rechecks_discount_against_the_new_price(client: FlaskClient, admin: Actor) -> None:
    package = _create(client, admin, priceCad="100", discount={"type": "FIXED", "value": "60"})
    response = client.patch(f"/api/v1/packages/{package['id']}", json={"priceCad": "50"}, headers=admin.headers)
    assert response.status_code == 400
    assert client.get(f"/api/v1/packages/{package['id']}", headers=admin.headers).get_json()["priceCad"] == "100"


@pytest.mark.ac("BR-8")
def test_draft_package_is_404_for_anonymous_and_user_but_visible_to_admin(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    draft = _create(client, admin, state="DRAFT")
    assert client.get(f"/api/v1/packages/{draft['id']}").status_code == 404
    assert client.get(f"/api/v1/packages/{draft['id']}", headers=user.headers).status_code == 404
    assert client.get(f"/api/v1/packages/{draft['id']}", headers=admin.headers).status_code == 200


@pytest.mark.ac("BR-6")
def test_delete_of_unknown_package_is_404(client: FlaskClient, admin: Actor) -> None:
    response = client.delete("/api/v1/packages/7c1d0c4e-1111-4222-8333-944455556666", headers=admin.headers)
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "PACKAGE_NOT_FOUND"


@pytest.mark.ac("BR-6")
def test_malformed_package_id_is_404_after_authentication(client: FlaskClient, admin: Actor) -> None:
    assert client.get("/api/v1/packages/not-a-uuid").status_code == 404
    response = client.get("/api/v1/packages/not-a-uuid", headers=admin.headers)
    assert response.get_json()["error"]["code"] == "PACKAGE_NOT_FOUND"
