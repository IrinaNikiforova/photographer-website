"""A stored language choice that differs from the URL prefix is changed by the page view (REQ-004 BR-24, AC-25)."""

from __future__ import annotations

import pytest
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from tests.support import FakeTransport, body_text, json_reply, replying

pytestmark = pytest.mark.api
LANGUAGE_COOKIE_NAME = "gn_lang="


def language_cookies(response: TestResponse) -> list[str]:
    """The gn_lang Set-Cookie headers of a response (empty when the response does not change the cookie)."""
    return [item for item in response.headers.getlist("Set-Cookie") if item.startswith(LANGUAGE_COOKIE_NAME)]


@pytest.mark.ac("AC-25", "BR-24")
def test_english_page_with_a_french_cookie_is_english_and_stores_english(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.get("/en/")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="en">' in text
    assert "Choose a package" in text
    cookies = language_cookies(response)
    assert len(cookies) == 1
    assert cookies[0].startswith("gn_lang=en;")


@pytest.mark.ac("AC-25", "BR-24")
def test_french_page_with_an_english_cookie_is_french_and_stores_french(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "en")
    response = client.get("/fr/")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="fr">' in text
    assert "Choisir un forfait" in text
    cookies = language_cookies(response)
    assert len(cookies) == 1
    assert cookies[0].startswith("gn_lang=fr;")


@pytest.mark.ac("AC-25", "BR-24")
def test_page_whose_prefix_matches_the_stored_choice_does_not_change_the_cookie(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.get("/fr/about")
    assert response.status_code == 200
    assert language_cookies(response) == []


@pytest.mark.ac("AC-25", "BR-3")
def test_visit_with_no_stored_choice_does_not_create_one(client: FlaskClient) -> None:
    response = client.get("/fr/")
    assert response.status_code == 200
    assert language_cookies(response) == []


@pytest.mark.ac("AC-25", "BR-24")
def test_a_not_found_page_under_a_prefix_does_not_change_the_cookie(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.get("/en/works")
    assert response.status_code == 404
    assert language_cookies(response) == []


@pytest.mark.ac("AC-25", "BR-24")
def test_a_redirect_under_a_prefix_does_not_change_the_cookie(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "en")
    response = client.get("/fr/client")
    assert response.status_code == 302
    assert language_cookies(response) == []


@pytest.mark.ac("AC-25", "BR-24")
def test_post_under_a_prefix_does_not_change_the_cookie(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.post("/en/sign-out", data={}, headers={"Origin": "http://localhost"})
    assert response.status_code == 403
    assert language_cookies(response) == []


@pytest.mark.ac("AC-1", "AC-25", "BR-3")
def test_root_opens_the_language_stored_by_the_last_english_page_view(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    assert client.get("/en/").status_code == 200
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/")


@pytest.mark.ac("AC-1", "AC-25", "BR-3")
def test_root_opens_the_language_stored_by_the_last_french_page_view(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", replying(json_reply(200, {"items": [], "nextCursor": None})))
    client.set_cookie("gn_lang", "en")
    assert client.get("/fr/packages").status_code == 200
    response = client.get("/")
    assert response.headers["Location"].endswith("/fr/")
