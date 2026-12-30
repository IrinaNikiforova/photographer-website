"""Sign in: the form, the token that stays on the server, one message for every failure, ADMIN notice, CSRF."""

from __future__ import annotations

import logging
import re

import pytest
from flask.testing import FlaskClient

from tests.support import (
    TEST_ORIGIN,
    FakeTransport,
    body_text,
    error_reply,
    form_token,
    json_reply,
    replying,
    sign_in,
    user_view,
)

pytestmark = pytest.mark.api
ERROR_BLOCK = re.compile(r'<ul class="errors".*?</ul>', re.DOTALL)
FAILED_SIGN_IN = "The e-mail or password is not correct."


@pytest.mark.ac("AC-11", "BR-16")
def test_sign_in_form_has_labelled_fields_and_static_forgot_text_without_a_link(client: FlaskClient) -> None:
    response = client.get("/en/sign-in")
    text = body_text(response)
    assert response.status_code == 200
    assert '<label for="sign-in-email">Email</label>' in text
    assert '<label for="sign-in-password">Password</label>' in text
    assert "Forgot your password? Contact the studio." in text
    assert "reset" not in text.lower()
    assert "gn_session=" in response.headers.getlist("Set-Cookie")[0]


@pytest.mark.ac("AC-16")
def test_successful_sign_in_redirects_to_the_client_area_and_forwards_the_token(
    client: FlaskClient, fake: FakeTransport
) -> None:
    response = sign_in(client, fake, token="x" * 43)
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/en/client")
    login = fake.calls("POST", "/api/v1/sessions")[0]
    assert login.body == {"email": "ann@example.com", "password": "Abc1!"}
    assert fake.calls("GET", "/api/v1/users/me")[0].token == "x" * 43


@pytest.mark.ac("AC-16")
def test_the_token_never_reaches_the_browser(client: FlaskClient, fake: FakeTransport) -> None:
    response = sign_in(client, fake, token="x" * 43)
    cookies = response.headers.getlist("Set-Cookie")
    assert all("x" * 43 not in item for item in cookies)
    page = client.get("/en/client")
    assert "x" * 43 not in page.get_data(as_text=True)
    assert "x" * 43 not in str(page.headers)


@pytest.mark.ac("AC-17", "BR-22")
def test_wrong_password_and_unknown_email_show_the_same_message(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("POST", "/api/v1/sessions", replying(error_reply(401, "AUTHENTICATION_FAILED")))
    token = form_token(client, "/en/sign-in")
    wrong_password = client.post(
        "/en/sign-in",
        data={"csrf_token": token, "email": "ann@example.com", "password": "Wrong1!"},
        headers={"Origin": TEST_ORIGIN},
    )
    unknown_email = client.post(
        "/en/sign-in",
        data={"csrf_token": token, "email": "nobody@example.com", "password": "Abc1!"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert wrong_password.status_code == 200 and unknown_email.status_code == 200
    first = ERROR_BLOCK.search(body_text(wrong_password))
    second = ERROR_BLOCK.search(body_text(unknown_email))
    assert first is not None and second is not None
    assert FAILED_SIGN_IN in first.group(0)
    assert first.group(0) == second.group(0)
    assert "English message from the API" not in body_text(wrong_password)


@pytest.mark.ac("AC-18", "BR-20")
def test_admin_sign_in_redirects_to_the_notice_and_the_client_area_is_not_shown(
    client: FlaskClient, fake: FakeTransport
) -> None:
    response = sign_in(client, fake, role="ADMIN")
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/en/client")
    fake.on("GET", "/api/v1/photos", replying(json_reply(200, {"items": [], "nextCursor": None})))
    notice = client.get(response.headers["Location"])
    text = body_text(notice)
    assert notice.status_code == 200
    assert "Admin tools are not part of this release." in text
    assert "Client area" not in text
    assert 'href="/en/client"' not in text
    assert fake.calls("GET", "/api/v1/photos") == []


@pytest.mark.ac("BR-20", "AC-18")
def test_admin_header_has_no_client_area_link_but_a_client_header_has_one(
    client: FlaskClient, fake: FakeTransport
) -> None:
    sign_in(client, fake, role="ADMIN")
    admin_page = body_text(client.get("/en/sign-in"))
    assert "Sign out" in admin_page
    assert "Client area" not in admin_page
    other = client.application.test_client()
    sign_in(other, fake, role="USER")
    client_page = body_text(other.get("/en/sign-in"))
    assert "Client area" in client_page
    assert 'href="/en/client"' in client_page


@pytest.mark.ac("AC-18", "BR-20")
def test_a_refresh_of_the_admin_notice_does_not_send_the_form_again(client: FlaskClient, fake: FakeTransport) -> None:
    response = sign_in(client, fake, role="ADMIN")
    assert response.status_code == 303
    assert len(fake.calls("POST", "/api/v1/sessions")) == 1
    client.get(response.headers["Location"])
    client.get(response.headers["Location"])
    assert len(fake.calls("POST", "/api/v1/sessions")) == 1


@pytest.mark.ac("BR-22")
def test_missing_fields_are_refused_without_calling_the_api(client: FlaskClient, fake: FakeTransport) -> None:
    token = form_token(client, "/en/sign-in")
    response = client.post(
        "/en/sign-in", data={"csrf_token": token, "email": "", "password": ""}, headers={"Origin": TEST_ORIGIN}
    )
    assert "Enter your e-mail and password." in body_text(response)
    assert fake.sent == []


@pytest.mark.ac("BR-22")
def test_post_without_the_csrf_token_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    form_token(client, "/en/sign-in")
    response = client.post(
        "/en/sign-in",
        data={"email": "ann@example.com", "password": "Abc1!"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert response.status_code == 403
    assert "The form could not be checked." in body_text(response)
    assert fake.sent == []


def test_post_from_another_site_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    token = form_token(client, "/en/sign-in")
    response = client.post(
        "/en/sign-in",
        data={"csrf_token": token, "email": "ann@example.com", "password": "Abc1!"},
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403
    assert fake.sent == []


def test_a_matching_referer_is_accepted_when_origin_is_absent(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on(
        "POST",
        "/api/v1/sessions",
        replying(json_reply(200, {"accessToken": "r" * 43, "tokenType": "Bearer", "expiresIn": 60})),
    )
    fake.on("GET", "/api/v1/users/me", replying(json_reply(200, user_view())))
    token = form_token(client, "/en/sign-in")
    response = client.post(
        "/en/sign-in",
        data={"csrf_token": token, "email": "ann@example.com", "password": "Abc1!"},
        headers={"Referer": "http://localhost/en/sign-in"},
    )
    assert response.status_code == 303


def test_a_post_with_neither_origin_nor_referer_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    token = form_token(client, "/en/sign-in")
    response = client.post("/en/sign-in", data={"csrf_token": token, "email": "ann@example.com", "password": "Abc1!"})
    assert response.status_code == 403
    assert fake.sent == []


@pytest.mark.ac("BR-22")
def test_sign_in_rotates_the_browser_identifier(client: FlaskClient, fake: FakeTransport) -> None:
    form_token(client, "/en/sign-in")
    before = client.get_cookie("gn_session")
    assert before is not None
    sign_in(client, fake)
    after = client.get_cookie("gn_session")
    assert after is not None
    assert after.value != before.value
    assert len(after.value) == 43


def test_sign_in_writes_no_secret_to_the_log(
    client: FlaskClient, fake: FakeTransport, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    sign_in(client, fake, token="x" * 43)
    client.get("/en/client")
    log = caplog.text
    assert "x" * 43 not in log
    assert "Abc1!" not in log
    assert "ann@example.com" not in log


@pytest.mark.ac("AC-3")
def test_french_sign_in_page_has_no_english_labels(client: FlaskClient) -> None:
    text = body_text(client.get("/fr/sign-in"))
    assert "Mot de passe" in text
    assert "Password" not in text
    assert "Sign in" not in text
    assert "Email" not in text
