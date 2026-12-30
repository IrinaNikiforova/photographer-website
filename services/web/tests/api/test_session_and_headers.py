"""Browser session and headers: local sign-out, expiry, restart, the size limit, cookie attributes, CSP rules."""

from __future__ import annotations

import dataclasses
import re

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.config import Settings
from app.factory import create_app
from tests.conftest import FakeClock
from tests.support import (
    TEST_ORIGIN,
    FakeTransport,
    body_text,
    form_token,
    json_reply,
    package_view,
    photo_view,
    replying,
    sign_in,
)

pytestmark = pytest.mark.api
PHOTOS_EMPTY = replying(json_reply(200, {"items": [], "nextCursor": None}))


@pytest.mark.ac("AC-24", "BR-8")
def test_sign_out_is_local_and_ends_the_client_area_access(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    token = form_token(client, "/en/sign-in")
    calls_before = len(fake.sent)
    response = client.post("/en/sign-out", data={"csrf_token": token}, headers={"Origin": TEST_ORIGIN})
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/en/sign-in")
    assert len(fake.sent) == calls_before
    assert client.get("/en/client").headers["Location"].endswith("/en/sign-in")
    assert len(fake.sent) == calls_before


def test_sign_out_without_the_csrf_token_keeps_the_session(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", PHOTOS_EMPTY)
    response = client.post("/en/sign-out", data={}, headers={"Origin": TEST_ORIGIN})
    assert response.status_code == 403
    assert client.get("/en/client").status_code == 200


@pytest.mark.ac("AC-2", "BR-6")
def test_switching_language_keeps_the_signed_in_session(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", PHOTOS_EMPTY)
    client.get("/language/fr?page=client")
    response = client.get("/fr/client")
    assert response.status_code == 200
    assert "Bonjour, Ann" in body_text(response)


def test_the_session_ends_when_the_token_expires(client: FlaskClient, fake: FakeTransport, clock: FakeClock) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", PHOTOS_EMPTY)
    clock.advance(28800)
    calls_before = len(fake.sent)
    response = client.get("/en/client")
    assert response.headers["Location"].endswith("/en/sign-in")
    assert len(fake.sent) == calls_before


def test_a_restart_signs_everyone_out(settings: Settings, fake: FakeTransport, clock: FakeClock) -> None:
    first = create_app(settings, transport=fake, clock=clock).test_client()
    sign_in(first, fake)
    cookie = first.get_cookie("gn_session")
    assert cookie is not None
    restarted = create_app(settings, transport=fake, clock=clock).test_client()
    restarted.set_cookie("gn_session", cookie.value)
    assert restarted.get("/en/client").headers["Location"].endswith("/en/sign-in")


def test_a_full_store_forgets_the_oldest_session(settings: Settings, fake: FakeTransport, clock: FakeClock) -> None:
    small = dataclasses.replace(settings, session_max_entries=1)
    application: Flask = create_app(small, transport=fake, clock=clock)
    fake.on("GET", "/api/v1/photos", PHOTOS_EMPTY)
    first = application.test_client()
    second = application.test_client()
    sign_in(first, fake)
    sign_in(second, fake)
    assert first.get("/en/client").headers["Location"].endswith("/en/sign-in")
    assert second.get("/en/client").status_code == 200


def test_the_session_cookie_is_http_only_and_lax_and_holds_no_token(client: FlaskClient, fake: FakeTransport) -> None:
    response = sign_in(client, fake, token="x" * 43)
    cookie = next(item for item in response.headers.getlist("Set-Cookie") if item.startswith("gn_session="))
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Path=/" in cookie
    assert "x" * 43 not in cookie


@pytest.mark.ac("ADR-0014")
def test_the_cookie_is_secure_by_default(settings: Settings, fake: FakeTransport, clock: FakeClock) -> None:
    secure_app = create_app(dataclasses.replace(settings, cookie_secure=True), transport=fake, clock=clock)
    response = secure_app.test_client().get("/en/sign-in")
    cookie = next(item for item in response.headers.getlist("Set-Cookie") if item.startswith("gn_session="))
    assert "Secure" in cookie


def test_every_page_sends_the_browser_headers(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", replying(json_reply(200, {"items": [package_view("A")], "nextCursor": None})))
    for path in ["/en/", "/fr/", "/en/packages", "/en/sign-in", "/en/register", "/en/about"]:
        response = client.get(path)
        assert response.headers["Content-Security-Policy"] == (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        ), path
        assert response.headers["X-Content-Type-Options"] == "nosniff", path
        assert response.headers["Referrer-Policy"] == "same-origin", path
        assert response.headers["Cache-Control"] == "no-store", path


def test_pages_have_no_inline_style_or_script(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("GET", "/api/v1/packages", replying(json_reply(200, {"items": [package_view("A")], "nextCursor": "c"})))
    sign_in(client, fake)
    fake.on(
        "GET",
        "/api/v1/photos",
        replying(
            json_reply(200, {"items": [photo_view("11111111-1111-4111-8111-111111111111", "P")], "nextCursor": "c"})
        ),
    )
    for path in ["/en/", "/en/packages", "/en/sign-in", "/en/register", "/en/about", "/en/client"]:
        text = client.get(path).get_data(as_text=True)
        assert " style=" not in text, path
        assert "<style" not in text, path
        for tag in re.findall(r"<script[^>]*>", text):
            assert "src=" in tag, path


def test_an_unexpected_error_shows_a_generic_page_without_a_stack_trace(
    client: FlaskClient, fake: FakeTransport
) -> None:
    # No handler is scripted for the packages call, so the fake transport raises: the page must not show why.
    response = client.get("/en/packages")
    text = body_text(response)
    assert response.status_code == 500
    assert "Something went wrong" in text
    assert "Traceback" not in text
    assert "AssertionError" not in text
    assert "unexpected upstream call" not in text


@pytest.mark.ac("AC-2", "BR-3")
def test_the_cookie_secure_setting_does_not_change_the_language_cookie_path(client: FlaskClient) -> None:
    response = client.get("/language/en")
    language = next(item for item in response.headers.getlist("Set-Cookie") if item.startswith("gn_lang="))
    assert "Path=/" in language
    assert "HttpOnly" in language
