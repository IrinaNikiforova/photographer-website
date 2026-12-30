"""Routing: health, the root redirect, the language switch, unknown routes and JSON errors on /api paths."""

from __future__ import annotations

import pytest
from flask.testing import FlaskClient

from tests.support import FakeTransport, body_text

pytestmark = pytest.mark.api


def test_health_answers_ok_without_calling_any_api(client: FlaskClient, fake: FakeTransport) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
    assert response.headers["Content-Type"].startswith("application/json")
    assert response.headers["X-Request-ID"]
    assert fake.sent == []


def test_health_refuses_post_with_json_405_and_allow_header(client: FlaskClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET, HEAD"
    assert response.get_json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_unknown_api_path_is_a_json_404(client: FlaskClient) -> None:
    response = client.get("/api/v1/nothing")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_well_formed_request_id_is_echoed_and_a_bad_one_is_replaced(client: FlaskClient) -> None:
    echoed = client.get("/api/v1/health", headers={"X-Request-ID": "abc-123"})
    assert echoed.headers["X-Request-ID"] == "abc-123"
    replaced = client.get("/api/v1/health", headers={"X-Request-ID": "bad value!"})
    assert replaced.headers["X-Request-ID"] not in {"bad value!", ""}


@pytest.mark.ac("AC-1", "BR-3")
def test_root_opens_english_without_a_stored_choice_even_for_a_french_browser(client: FlaskClient) -> None:
    response = client.get("/", headers={"Accept-Language": "fr"})
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/")


@pytest.mark.ac("AC-1", "BR-3")
def test_root_opens_the_stored_french_choice(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.get("/")
    assert response.headers["Location"].endswith("/fr/")


def test_root_ignores_an_unknown_stored_value(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "de")
    assert client.get("/").headers["Location"].endswith("/en/")


@pytest.mark.ac("AC-2", "BR-3")
def test_language_switch_stores_the_choice_and_returns_to_the_same_page(client: FlaskClient) -> None:
    response = client.get("/language/fr?page=packages")
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/fr/packages")
    cookies = response.headers.getlist("Set-Cookie")
    language_cookie = next(item for item in cookies if item.startswith("gn_lang=fr"))
    assert "HttpOnly" in language_cookie
    assert "SameSite=Lax" in language_cookie
    assert "Path=/" in language_cookie
    assert "Secure" not in language_cookie  # the test settings turn WEB_COOKIE_SECURE off


@pytest.mark.ac("AC-2")
def test_language_switch_refuses_an_unknown_language(client: FlaskClient) -> None:
    assert client.get("/language/de").status_code == 404


@pytest.mark.ac("AC-2")
def test_language_switch_takes_no_free_redirect_target(client: FlaskClient) -> None:
    response = client.get("/language/en?page=https://evil.example/")
    assert response.headers["Location"].endswith("/en/")


@pytest.mark.ac("AC-4", "BR-7")
def test_works_page_is_not_found_in_both_languages(client: FlaskClient) -> None:
    english = client.get("/en/works")
    assert english.status_code == 404
    assert "Page not found" in body_text(english)
    french = client.get("/fr/works")
    assert french.status_code == 404
    assert "Page introuvable" in body_text(french)
    assert 'lang="fr"' in body_text(french)


def test_unknown_language_prefix_is_not_found(client: FlaskClient) -> None:
    assert client.get("/de/packages").status_code == 404


def test_error_pages_are_html_with_the_security_headers(client: FlaskClient) -> None:
    response = client.get("/en/nothing")
    assert response.status_code == 404
    assert response.mimetype == "text/html"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
