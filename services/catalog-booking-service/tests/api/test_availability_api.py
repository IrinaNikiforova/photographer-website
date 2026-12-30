"""API tests for the availability calendar (REQ-003 BR-15, BR-22, BR-23; design 6.3; contract GET /availability)."""

from __future__ import annotations

from flask.testing import FlaskClient

from tests.support import Actor, FakeUserDirectory, error_code

WINTER_SLOTS = [f"2027-01-18T{13 + hour:02d}:00:00Z" for hour in range(8)]  # 08:00 to 15:00 EST


def test_calendar_lists_eight_slots_from_0800_to_1500_local_time(client: FlaskClient, user: Actor) -> None:
    response = client.get("/api/v1/availability?date=2027-01-18", headers=user.headers)
    assert response.status_code == 200
    body = response.get_json()
    assert body["date"] == "2027-01-18"
    assert body["timeZone"] == "America/Toronto"
    assert [slot["startsAt"] for slot in body["slots"]] == WINTER_SLOTS
    assert body["slots"][-1]["endsAt"] == "2027-01-18T21:00:00Z"  # the last slot runs 15:00 to 16:00 local


def test_summer_calendar_uses_daylight_saving_time(client: FlaskClient, user: Actor) -> None:
    body = client.get("/api/v1/availability?date=2027-07-12", headers=user.headers).get_json()
    assert body["slots"][0]["startsAt"] == "2027-07-12T12:00:00Z"  # 08:00 EDT


def test_calendar_refuses_anonymous_callers(client: FlaskClient) -> None:
    response = client.get("/api/v1/availability?date=2027-01-18")
    assert response.status_code == 401
    assert error_code(response) == "AUTHENTICATION_REQUIRED"


def test_calendar_is_401_for_a_blocked_user(client: FlaskClient, user: Actor, directory: FakeUserDirectory) -> None:
    directory.block(user)
    assert client.get("/api/v1/availability?date=2027-01-18", headers=user.headers).status_code == 401


def test_booked_slot_is_removed_and_the_next_hour_stays_free(client: FlaskClient, admin: Actor, user: Actor) -> None:
    created = client.post(
        "/api/v1/bookings",
        json={"startsAt": "2027-01-18T13:00:00Z", "numberOfPeople": 1},
        headers=user.headers,
    )
    assert created.status_code == 201
    slots = [
        s["startsAt"]
        for s in client.get("/api/v1/availability?date=2027-01-18", headers=admin.headers).get_json()["slots"]
    ]
    assert "2027-01-18T13:00:00Z" not in slots  # the 08:00 slot is occupied (AC-27)
    assert "2027-01-18T14:00:00Z" in slots  # the 09:00 slot is still free


def test_cancelled_booking_frees_its_slot_in_the_calendar(client: FlaskClient, user: Actor) -> None:
    created = client.post(
        "/api/v1/bookings", json={"startsAt": "2027-01-18T13:00:00Z", "numberOfPeople": 1}, headers=user.headers
    ).get_json()
    client.post(f"/api/v1/bookings/{created['id']}/cancellation", headers=user.headers)
    slots = [
        s["startsAt"]
        for s in client.get("/api/v1/availability?date=2027-01-18", headers=user.headers).get_json()["slots"]
    ]
    assert "2027-01-18T13:00:00Z" in slots


def test_missing_or_invalid_date_is_refused(client: FlaskClient, user: Actor) -> None:
    missing = client.get("/api/v1/availability", headers=user.headers)
    assert missing.status_code == 400
    assert missing.get_json()["error"]["details"] == [{"field": "date", "code": "REQUIRED", "message": "is required"}]
    for bad in ("2027-02-30", "18-01-2027", "tomorrow"):
        response = client.get(f"/api/v1/availability?date={bad}", headers=user.headers)
        assert response.status_code == 400
        assert response.get_json()["error"]["details"][0]["code"] == "INVALID"
