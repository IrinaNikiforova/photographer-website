"""API tests for bookings and their slots (REQ-003 BR-7, BR-9, BR-10, BR-15 to BR-26; AC-7 to AC-9, AC-20 to AC-24,
AC-26 to AC-30, AC-35 to AC-43, AC-45).

Slots: starts are on the hour from 08:00 to 15:00 in America/Toronto; the test days are fixed dates in winter (EST,
UTC-5), so the expected UTC instants are written out.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from flask import Flask
from flask.testing import FlaskClient

from tests.support import Actor, FakeUserDirectory, error_code, package_body, tax_keys

M_0800 = "2027-01-18T13:00:00Z"  # 08:00 EST
M_0900 = "2027-01-18T14:00:00Z"  # 09:00 EST
M_1500 = "2027-01-18T20:00:00Z"  # 15:00 EST, last start
M_1600 = "2027-01-18T21:00:00Z"  # 16:00 EST, not a start
M_0830 = "2027-01-18T13:30:00Z"  # 08:30 EST, off the grid


def _package(client: FlaskClient, admin: Actor, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/v1/packages", json=package_body(**overrides), headers=admin.headers)
    assert response.status_code == 201, response.get_json()
    body: dict[str, Any] = response.get_json()
    return body


def _book(client: FlaskClient, actor: Actor, starts_at: str, **extra: Any) -> Any:
    body: dict[str, Any] = {"startsAt": starts_at, "numberOfPeople": 2}
    body.update(extra)
    return client.post("/api/v1/bookings", json=body, headers=actor.headers)


def _booked(client: FlaskClient, actor: Actor, starts_at: str, **extra: Any) -> dict[str, Any]:
    response = _book(client, actor, starts_at, **extra)
    assert response.status_code == 201, response.get_json()
    body: dict[str, Any] = response.get_json()
    return body


def _free_starts(client: FlaskClient, actor: Actor, day: str = "2027-01-18") -> list[str]:
    response = client.get(f"/api/v1/availability?date={day}", headers=actor.headers)
    assert response.status_code == 200
    return [slot["startsAt"] for slot in response.get_json()["slots"]]


@pytest.mark.ac("AC-7", "BR-7", "BR-10", "BR-15")
def test_user_chooses_a_published_package_and_an_available_slot(client: FlaskClient, admin: Actor, user: Actor) -> None:
    package = _package(client, admin, name="Yoga session", priceCad="120", state="PUBLISHED")
    response = _book(client, user, M_0800, packageId=package["id"], numberOfPeople=3)
    assert response.status_code == 201
    booking = response.get_json()
    assert booking["userId"] == user.user_id
    assert booking["packageId"] == package["id"]
    assert booking["package"]["name"] == "Yoga session"
    assert booking["package"]["priceCad"] == "120"
    assert booking["startsAt"] == M_0800
    assert booking["endsAt"] == "2027-01-18T14:00:00Z"
    assert booking["numberOfPeople"] == 3
    assert booking["status"] == "ACTIVE"


@pytest.mark.ac("AC-7", "BR-7", "BR-12")
def test_booking_json_has_no_tax_keys_and_the_package_price_is_the_stored_price(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    package = _package(client, admin, priceCad="10.1234", state="PUBLISHED")
    booked = _booked(client, user, M_0800, packageId=package["id"])
    fetched = client.get(f"/api/v1/bookings/{booked['id']}", headers=user.headers).get_json()
    for body in (booked, fetched):
        assert tax_keys(body) == []
        assert tax_keys(body["package"]) == []
        assert body["package"]["priceCad"] == package["priceCad"] == "10.1234"


@pytest.mark.ac("AC-8", "BR-9", "BR-25")
def test_blocked_user_cannot_choose_a_package(
    client: FlaskClient, admin: Actor, user: Actor, directory: FakeUserDirectory
) -> None:
    package = _package(client, admin, state="PUBLISHED")
    directory.block(user)
    response = _book(client, user, M_0800, packageId=package["id"])
    assert response.status_code == 401
    assert error_code(response) == "AUTHENTICATION_FAILED"
    assert M_0800 in _free_starts(client, admin)  # nothing was booked


@pytest.mark.ac("AC-9", "BR-18")
def test_same_package_chosen_twice_makes_two_separate_bookings(client: FlaskClient, admin: Actor, user: Actor) -> None:
    package = _package(client, admin, state="PUBLISHED")
    first = _booked(client, user, M_0800, packageId=package["id"])
    second = _booked(client, user, M_0900, packageId=package["id"])
    assert first["id"] != second["id"]
    assert client.get(f"/api/v1/bookings/{first['id']}", headers=user.headers).get_json() == first


@pytest.mark.ac("AC-20", "BR-16")
def test_admin_books_a_predefined_user_with_a_package(
    client: FlaskClient, admin: Actor, user: Actor, directory: FakeUserDirectory
) -> None:
    package = _package(client, admin, state="PUBLISHED")
    booking = _booked(client, admin, M_0800, packageId=package["id"], userId=user.user_id)
    assert booking["userId"] == user.user_id
    assert booking["packageId"] == package["id"]
    assert directory.lookup_calls == [user.user_id]


@pytest.mark.ac("AC-20", "BR-16")
def test_admin_booking_for_an_unknown_user_is_refused(client: FlaskClient, admin: Actor) -> None:
    response = _book(client, admin, M_0800, userId="7c1d0c4e-1111-4222-8333-944455556666")
    assert response.status_code == 400
    assert response.get_json()["error"]["details"] == [
        {"field": "userId", "code": "UNKNOWN_USER", "message": "the user does not exist"}
    ]
    assert M_0800 in _free_starts(client, admin)


@pytest.mark.ac("AC-21", "BR-15")
def test_user_booking_stores_the_chosen_day_and_slot(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_1500)
    assert booking["startsAt"] == M_1500
    assert booking["endsAt"] == "2027-01-18T21:00:00Z"
    assert M_1500 not in _free_starts(client, user)


@pytest.mark.ac("AC-22", "BR-17")
def test_user_and_admin_can_change_the_slot_of_a_booking(client: FlaskClient, admin: Actor, user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    by_user = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0900}, headers=user.headers)
    assert by_user.status_code == 200
    assert by_user.get_json()["startsAt"] == M_0900
    by_admin = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0800}, headers=admin.headers)
    assert by_admin.status_code == 200
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()["startsAt"] == M_0800


@pytest.mark.ac("AC-22", "BR-17")
def test_change_to_the_same_slot_of_the_same_booking_is_allowed(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    response = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0800}, headers=user.headers)
    assert response.status_code == 200


@pytest.mark.ac("AC-23", "BR-17")
def test_another_user_cannot_change_a_booking(client: FlaskClient, user: Actor, other_user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    response = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0900}, headers=other_user.headers)
    assert response.status_code == 403
    assert error_code(response) == "ACCESS_DENIED"
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()["startsAt"] == M_0800


@pytest.mark.ac("AC-24", "BR-7")
def test_admin_chooses_a_package_for_self(client: FlaskClient, admin: Actor) -> None:
    package = _package(client, admin, state="PUBLISHED")
    booking = _booked(client, admin, M_0800, packageId=package["id"])
    assert booking["userId"] == admin.user_id


@pytest.mark.ac("AC-26", "BR-7")
def test_anonymous_caller_cannot_choose_a_package(client: FlaskClient, admin: Actor) -> None:
    package = _package(client, admin, state="PUBLISHED")
    response = client.post(
        "/api/v1/bookings", json={"startsAt": M_0800, "numberOfPeople": 2, "packageId": package["id"]}
    )
    assert response.status_code == 401
    assert error_code(response) == "AUTHENTICATION_REQUIRED"


@pytest.mark.ac("AC-27", "BR-23")
def test_occupied_slot_is_refused_and_the_existing_booking_is_unchanged(
    client: FlaskClient, user: Actor, other_user: Actor
) -> None:
    existing = _booked(client, user, M_0800)
    response = _book(client, other_user, M_0800)
    assert response.status_code == 409
    assert error_code(response) == "SLOT_UNAVAILABLE"
    assert client.get(f"/api/v1/bookings/{existing['id']}", headers=user.headers).get_json() == existing


@pytest.mark.ac("AC-27", "BR-23")
def test_two_concurrent_requests_for_one_slot_give_one_201_and_one_409(
    app: Flask, admin: Actor, user: Actor, other_user: Actor
) -> None:
    barrier = threading.Barrier(2)
    statuses: list[int] = []
    lock = threading.Lock()

    def attempt(actor: Actor) -> None:
        with app.test_client() as own_client:
            barrier.wait(timeout=10)
            response = _book(own_client, actor, M_1500)
            with lock:
                statuses.append(response.status_code)

    threads = [threading.Thread(target=attempt, args=(actor,)) for actor in (user, other_user)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert sorted(statuses) == [201, 409]


@pytest.mark.ac("AC-28", "BR-20")
def test_booking_without_a_package_is_stored_with_no_package(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    assert booking["packageId"] is None
    assert booking["package"] is None


@pytest.mark.ac("AC-29", "BR-21", "BR-24")
def test_admin_or_booking_user_cancels_and_the_slot_is_freed(client: FlaskClient, admin: Actor, user: Actor) -> None:
    by_user = _booked(client, user, M_0800)
    cancelled = client.post(f"/api/v1/bookings/{by_user['id']}/cancellation", headers=user.headers)
    assert cancelled.status_code == 200
    assert cancelled.get_json()["status"] == "CANCELLED"
    assert M_0800 in _free_starts(client, admin)

    by_admin = _booked(client, user, M_0900)
    response = client.post(f"/api/v1/bookings/{by_admin['id']}/cancellation", headers=admin.headers)
    assert response.get_json()["status"] == "CANCELLED"
    assert M_0900 in _free_starts(client, admin)


@pytest.mark.ac("AC-29", "BR-24")
def test_cancelling_twice_is_idempotent(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    first = client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=user.headers)
    second = client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=user.headers)
    assert first.status_code == second.status_code == 200
    assert second.get_json()["status"] == "CANCELLED"


@pytest.mark.ac("AC-30", "BR-21")
def test_another_user_cannot_cancel_a_booking(client: FlaskClient, user: Actor, other_user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=other_user.headers)
    assert response.status_code == 403
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()["status"] == "ACTIVE"


@pytest.mark.ac("AC-35", "BR-26")
def test_user_choosing_a_draft_package_gets_404_and_admin_gets_409(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    # AC-35 (owner decision of 2026-12-10): a draft is hidden from a USER, so 404 PACKAGE_NOT_FOUND; an ADMIN sees it
    # and is refused with 409 PACKAGE_NOT_PUBLISHED (contract 1.0.1). This replaces the earlier 400 NOT_CHOOSABLE for
    # both callers, which the 1.0.0 contract gave while AC-35 was Proposed.
    draft = _package(client, admin, state="DRAFT")
    hidden = _book(client, user, M_0800, packageId=draft["id"])
    assert hidden.status_code == 404
    assert error_code(hidden) == "PACKAGE_NOT_FOUND"
    refused = _book(client, admin, M_0800, packageId=draft["id"])
    assert refused.status_code == 409
    assert error_code(refused) == "PACKAGE_NOT_PUBLISHED"
    assert M_0800 in _free_starts(client, admin)  # neither refusal created a booking


@pytest.mark.ac("AC-35", "BR-26")
def test_draft_package_refusal_leaves_the_existing_bookings_unchanged(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    published = _package(client, admin, state="PUBLISHED")
    booking = _booked(client, user, M_0800, packageId=published["id"])
    draft = _package(client, admin, state="DRAFT")
    assert _book(client, user, M_0900, packageId=draft["id"]).status_code == 404
    assert _book(client, admin, M_0900, packageId=draft["id"]).status_code == 409
    kept = client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()
    assert kept["status"] == "ACTIVE"
    assert kept["packageId"] == published["id"]
    assert M_0900 in _free_starts(client, admin)


@pytest.mark.ac("BR-26")
def test_unknown_package_id_is_404_package_not_found_for_user_and_admin(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    # An unknown package is 404 PACKAGE_NOT_FOUND for every caller (owner decision of 2026-12-10, contract 1.0.1).
    # It was 400 NOT_CHOOSABLE before; AC-35 covers only drafts, so this test is traced to BR-26 (must be PUBLISHED).
    unknown_id = "7c1d0c4e-1111-4222-8333-944455556666"
    for actor in (user, admin):
        response = _book(client, actor, M_0800, packageId=unknown_id)
        assert response.status_code == 404
        assert error_code(response) == "PACKAGE_NOT_FOUND"
    assert M_0800 in _free_starts(client, admin)  # neither refusal created a booking


@pytest.mark.ac("AC-36", "BR-22")
def test_start_off_the_grid_is_refused(client: FlaskClient, user: Actor) -> None:
    response = _book(client, user, M_0830)
    assert response.status_code == 400
    assert response.get_json()["error"]["details"][0]["code"] == "NOT_A_SLOT"
    assert M_0800 in _free_starts(client, user)


@pytest.mark.ac("AC-36", "BR-22")
def test_start_at_16_00_is_refused_as_not_a_slot(client: FlaskClient, user: Actor) -> None:
    response = _book(client, user, M_1600)
    assert response.status_code == 400
    assert response.get_json()["error"]["details"][0] == {
        "field": "startsAt",
        "code": "NOT_A_SLOT",
        "message": "must be a slot start: an hour from 08:00 to 15:00 in the calendar time zone",
    }


@pytest.mark.ac("AC-37", "BR-23")
def test_short_package_still_occupies_the_whole_slot(client: FlaskClient, admin: Actor, user: Actor) -> None:
    short = _package(client, admin, durationHours=0, durationMinutes=1, state="PUBLISHED")
    long_package = _package(client, admin, durationHours=1, durationMinutes=0, state="PUBLISHED")
    _booked(client, user, M_0800, packageId=short["id"])
    refused = _book(client, user, M_0800, packageId=long_package["id"])
    assert refused.status_code == 409
    assert error_code(refused) == "SLOT_UNAVAILABLE"
    _booked(client, user, M_0900, packageId=long_package["id"])


@pytest.mark.ac("AC-38", "BR-24")
def test_slot_of_a_cancelled_booking_can_be_booked_again(client: FlaskClient, user: Actor, other_user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=user.headers)
    again = _book(client, other_user, M_0800)
    assert again.status_code == 201


@pytest.mark.ac("AC-39", "BR-25")
def test_number_of_people_is_stored_in_the_booking(client: FlaskClient, admin: Actor) -> None:
    package = _package(client, admin, peopleMin=2, peopleMax=4, state="PUBLISHED")
    booking = _booked(client, admin, M_0800, packageId=package["id"], numberOfPeople=3)
    assert booking["numberOfPeople"] == 3
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=admin.headers).get_json()["numberOfPeople"] == 3


@pytest.mark.ac("AC-40", "BR-25")
def test_booking_without_number_of_people_is_refused(client: FlaskClient, user: Actor) -> None:
    response = client.post("/api/v1/bookings", json={"startsAt": M_0800}, headers=user.headers)
    assert response.status_code == 400
    assert response.get_json()["error"]["details"] == [
        {"field": "numberOfPeople", "code": "REQUIRED", "message": "is required"}
    ]
    assert M_0800 in _free_starts(client, user)


@pytest.mark.ac("AC-41", "BR-25")
def test_number_of_people_is_not_checked_against_the_package_range(
    client: FlaskClient, admin: Actor, user: Actor
) -> None:
    package = _package(client, admin, peopleMin=2, peopleMax=4, state="PUBLISHED")
    booking = _booked(client, user, M_0800, packageId=package["id"], numberOfPeople=6)
    assert booking["numberOfPeople"] == 6


@pytest.mark.ac("AC-42", "BR-22")
def test_slot_starting_at_15_00_runs_to_16_00(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_1500)
    assert booking["startsAt"] == M_1500
    assert booking["endsAt"] == "2027-01-18T21:00:00Z"  # 16:00 EST


@pytest.mark.ac("AC-43", "BR-24")
def test_booking_on_todays_last_slot_can_be_cancelled_with_no_time_limit(client: FlaskClient, user: Actor) -> None:
    """The service has no clock rule for cancellation. Today's 15:00 slot (Toronto) is the closest slot the
    calendar offers, and it is cancelled like any other booking."""
    today = datetime.now(ZoneInfo("America/Toronto")).date()
    instant = datetime(today.year, today.month, today.day, 15, 0, tzinfo=ZoneInfo("America/Toronto")).astimezone(UTC)
    booking = _booked(client, user, instant.strftime("%Y-%m-%dT%H:%M:%SZ"))
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=user.headers)
    assert response.status_code == 200
    assert response.get_json()["status"] == "CANCELLED"


@pytest.mark.ac("AC-45", "BR-26")
def test_unpublishing_a_package_keeps_its_active_bookings(client: FlaskClient, admin: Actor, user: Actor) -> None:
    package = _package(client, admin, state="PUBLISHED")
    booking = _booked(client, user, M_0800, packageId=package["id"])
    client.patch(f"/api/v1/packages/{package['id']}", json={"state": "DRAFT"}, headers=admin.headers)
    kept = client.get(f"/api/v1/bookings/{booking['id']}", headers=user.headers).get_json()
    assert kept["status"] == "ACTIVE"
    assert kept["packageId"] == package["id"]
    assert M_0800 not in _free_starts(client, admin)


@pytest.mark.ac("AC-22", "BR-24")
def test_cancelled_booking_cannot_be_changed(client: FlaskClient, user: Actor) -> None:
    booking = _booked(client, user, M_0800)
    client.post(f"/api/v1/bookings/{booking['id']}/cancellation", headers=user.headers)
    response = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0900}, headers=user.headers)
    assert response.status_code == 409
    assert error_code(response) == "BOOKING_NOT_CHANGEABLE"


@pytest.mark.ac("BR-23", "AC-27")
def test_change_onto_an_occupied_slot_is_refused(client: FlaskClient, user: Actor, other_user: Actor) -> None:
    _booked(client, other_user, M_0900)
    booking = _booked(client, user, M_0800)
    response = client.patch(f"/api/v1/bookings/{booking['id']}", json={"startsAt": M_0900}, headers=user.headers)
    assert response.status_code == 409
    assert error_code(response) == "SLOT_UNAVAILABLE"


@pytest.mark.ac("BR-16")
def test_user_cannot_book_for_another_user(client: FlaskClient, user: Actor, other_user: Actor) -> None:
    response = _book(client, user, M_0800, userId=other_user.user_id)
    assert response.status_code == 403
    assert error_code(response) == "ACCESS_DENIED"


@pytest.mark.ac("BR-22", "BR-15")
def test_booking_date_and_time_must_be_a_real_timestamp_with_a_zone(client: FlaskClient, user: Actor) -> None:
    response = _book(client, user, "2027-01-18 13:00")
    assert response.status_code == 400
    assert response.get_json()["error"]["details"][0]["field"] == "startsAt"
    assert _book(client, user, "2027-02-30T13:00:00Z").status_code == 400


@pytest.mark.ac("BR-17", "BR-21")
def test_bookings_read_requires_owner_or_admin(
    client: FlaskClient, admin: Actor, user: Actor, other_user: Actor
) -> None:
    booking = _booked(client, user, M_0800)
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=other_user.headers).status_code == 403
    assert client.get(f"/api/v1/bookings/{booking['id']}", headers=admin.headers).status_code == 200
    missing = "7c1d0c4e-1111-4222-8333-944455556666"
    assert client.get(f"/api/v1/bookings/{missing}", headers=other_user.headers).status_code == 403
    assert client.get(f"/api/v1/bookings/{missing}", headers=admin.headers).status_code == 404
    malformed = client.get("/api/v1/bookings/not-a-uuid", headers=other_user.headers)
    assert malformed.status_code == 404
    assert error_code(malformed) == "BOOKING_NOT_FOUND"
