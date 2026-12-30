"""Public pages: Packages (published only, no time slots for anonymous visitors), EN and FR.

Home is covered in test_home_page.py and About in test_about_page.py.
"""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from app.upstream import RawReply
from tests.support import (
    ENGLISH_API_MESSAGE,
    FakeTransport,
    body_text,
    error_reply,
    json_reply,
    package_view,
    replying,
    sign_in,
)

pytestmark = pytest.mark.api


def catalog_page(items: list[dict[str, object]], next_cursor: str | None = None) -> object:
    return replying(json_reply(200, {"items": items, "nextCursor": next_cursor}))


@pytest.mark.ac("BR-1")
def test_home_is_english_by_default_and_links_to_english_packages(client: FlaskClient) -> None:
    response = client.get("/en/")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="en">' in text
    assert "Choose a package" in text
    assert 'href="/en/packages"' in text
    assert "Works" not in text  # no Works item in the navigation (AC-4)


def test_home_in_french_has_french_text_and_no_english_call_to_action(client: FlaskClient) -> None:
    text = body_text(client.get("/fr/"))
    assert '<html lang="fr">' in text
    assert "Choisir un forfait" in text
    assert "Choose a package" not in text
    assert "Œuvres" not in text


@pytest.mark.ac("AC-5", "BR-12", "BR-14")
def test_anonymous_packages_show_published_packages_with_no_time_slots(
    client: FlaskClient, fake: FakeTransport
) -> None:
    fake.on(
        "GET",
        "/api/v1/packages",
        catalog_page([package_view("Portrait"), package_view("Unpublished", state="DRAFT")]),
    )
    response = client.get("/en/packages")
    text = body_text(response)
    assert response.status_code == 200
    assert "Portrait" in text
    assert "Unpublished" not in text
    assert "120.00 CAD" in text
    assert "Duration: 60 min" in text
    assert "People: 1\u20132" in text
    assert "Sign in to see available times and book a session." in text
    sent = fake.calls("GET", "/api/v1/packages")[0]
    assert sent.headers.get("Authorization") is None
    assert fake.calls("GET", "/api/v1/availability") == []


@pytest.mark.ac("AC-5")
def test_packages_show_discount_text_and_on_request_people(client: FlaskClient, fake: FakeTransport) -> None:
    item = package_view("Family", discount={"type": "PERCENT", "value": "10"})
    item["peopleMin"] = None
    item["peopleMax"] = None
    fake.on("GET", "/api/v1/packages", catalog_page([item]))
    text = body_text(client.get("/en/packages"))
    assert "Discount: 10%" in text
    assert "People: on request" in text


@pytest.mark.ac("BR-13")
def test_signed_in_visitor_sends_the_token_and_drafts_stay_hidden(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/packages", catalog_page([package_view("Secret draft", state="DRAFT")]))
    response = client.get("/en/packages")
    assert "Secret draft" not in body_text(response)
    assert "Sign in to see available times" not in body_text(response)
    sent = fake.calls("GET", "/api/v1/packages")[-1]
    assert sent.headers["Authorization"] == "Bearer " + "t" * 43


@pytest.mark.ac("BR-13", "AC-10")
def test_blocked_visitor_loses_the_session_on_the_packages_page(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/packages", replying(error_reply(401, "AUTHENTICATION_FAILED")))
    response = client.get("/en/packages")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/sign-in")
    calls_before = len(fake.sent)
    assert client.get("/en/client").headers["Location"].endswith("/en/sign-in")
    assert len(fake.sent) == calls_before


@pytest.mark.ac("AC-3", "BR-4")
def test_french_unavailable_page_is_french_and_hides_the_api_text(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", replying(error_reply(503, "SERVICE_UNAVAILABLE")))
    response = client.get("/fr/packages")
    text = body_text(response)
    assert response.status_code == 503
    assert "Service indisponible" in text
    assert ENGLISH_API_MESSAGE not in text
    assert "Service unavailable" not in text


@pytest.mark.ac("AC-5")
def test_packages_next_page_is_offered_as_load_more_and_is_requested_with_its_cursor(
    client: FlaskClient, fake: FakeTransport
) -> None:
    fake.on("GET", "/api/v1/packages", catalog_page([package_view("First")], next_cursor="cursor-2"))
    text = body_text(client.get("/en/packages"))
    assert 'data-load-more="packages-list"' in text
    assert "cursor=cursor-2" in text
    assert "/static/js/load-more.js" in text
    fake.on("GET", "/api/v1/packages", catalog_page([package_view("Second")], None))
    text = body_text(client.get("/en/packages?cursor=cursor-2"))
    assert fake.calls("GET", "/api/v1/packages")[-1].query == {"cursor": "cursor-2"}
    assert "Second" in text
    assert "data-load-more" not in text


@pytest.mark.ac("AC-3", "BR-5")
def test_french_packages_keep_names_as_entered_and_translate_the_labels(
    client: FlaskClient, fake: FakeTransport
) -> None:
    fake.on("GET", "/api/v1/packages", catalog_page([package_view("Portrait")]))
    text = body_text(client.get("/fr/packages"))
    assert "Portrait" in text
    assert "Durée: 60 min" in text
    assert "Duration" not in text
    assert "Connectez-vous pour voir les créneaux disponibles" in text


def test_packages_with_no_published_items_show_the_empty_text(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", catalog_page([]))
    assert "No packages are published yet." in body_text(client.get("/en/packages"))


@pytest.mark.ac("AC-3", "BR-4")
@pytest.mark.parametrize(
    ("path", "expected_title"),
    [("/en/packages", "Photo packages | Studio Lumière"), ("/fr/packages", "Forfaits photo | Studio Lumière")],
)
def test_packages_title_is_plain_text_in_both_languages(
    client: FlaskClient, fake: FakeTransport, path: str, expected_title: str
) -> None:
    fake.on("GET", "/api/v1/packages", catalog_page([package_view("Portrait")]))
    text = body_text(client.get(path))
    match = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
    assert match is not None
    assert match.group(1) == expected_title
    assert "<" not in match.group(1)


@pytest.mark.ac("AC-5")
def test_a_cursor_the_catalog_refuses_opens_the_first_page(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on(
        "GET",
        "/api/v1/packages",
        replying(error_reply(400, "VALIDATION_FAILED", [{"field": "cursor", "code": "INVALID"}])),
        catalog_page([package_view("First page")]),
    )
    response = client.get("/en/packages?cursor=not-a-cursor")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/packages")
    assert "service" not in body_text(response).lower()
    first_page = client.get(response.headers["Location"])
    assert first_page.status_code == 200
    assert "First page" in body_text(first_page)
    assert fake.calls("GET", "/api/v1/packages")[0].query == {"cursor": "not-a-cursor"}


@pytest.mark.ac("AC-5")
def test_a_refused_cursor_is_logged_without_its_value(
    client: FlaskClient, fake: FakeTransport, caplog: pytest.LogCaptureFixture
) -> None:
    fake.on(
        "GET",
        "/api/v1/packages",
        replying(error_reply(400, "VALIDATION_FAILED", [{"field": "cursor", "code": "INVALID"}])),
        catalog_page([package_view("First page")]),
    )
    with caplog.at_level("WARNING", logger="web.error_map"):
        response = client.get("/en/packages?cursor=secret-cursor-value")
    assert response.status_code == 302
    assert "refused a paging cursor" in caplog.text
    assert "secret-cursor-value" not in caplog.text


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize(
    "reply",
    [
        error_reply(400, "VALIDATION_FAILED", [{"field": "name", "code": "INVALID"}]),
        error_reply(400, "NOT_A_CURSOR_CODE", [{"field": "cursor", "code": "INVALID"}]),
    ],
)
def test_another_bad_request_with_a_cursor_is_not_taken_for_a_refused_cursor(
    client: FlaskClient, fake: FakeTransport, reply: RawReply
) -> None:
    fake.on("GET", "/api/v1/packages", replying(reply))
    response = client.get("/en/packages?cursor=some-cursor")
    assert response.status_code == 503
    assert "The service is temporarily unavailable." in body_text(response)


@pytest.mark.ac("AC-5")
def test_a_bad_request_without_a_cursor_is_still_the_unavailable_page(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", replying(error_reply(400, "VALIDATION_FAILED")))
    response = client.get("/en/packages")
    assert response.status_code == 503
    assert "The service is temporarily unavailable." in body_text(response)
