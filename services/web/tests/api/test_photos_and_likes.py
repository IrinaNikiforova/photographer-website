"""Full-size image route and like or unlike, with the visibility rules (REQ-004 BR-9, BR-11, AC-21 to AC-23)."""

from __future__ import annotations

import base64

import pytest
from flask.testing import FlaskClient

from tests.support import TEST_ORIGIN, FakeTransport, body_text, error_reply, form_token, json_reply, replying, sign_in

pytestmark = pytest.mark.api
PHOTO = "11111111-1111-4111-8111-111111111111"
IMAGE_BYTES = b"\xff\xd8\xff\xe0 fake jpeg bytes"


def content_reply() -> object:
    payload = {"contentBase64": base64.b64encode(IMAGE_BYTES).decode("ascii"), "contentType": "image/jpeg"}
    return replying(json_reply(200, payload))


@pytest.mark.ac("AC-22", "BR-9")
def test_image_route_serves_the_full_bytes_with_private_no_store_headers(
    client: FlaskClient, fake: FakeTransport
) -> None:
    sign_in(client, fake)
    fake.on("GET", f"/api/v1/photos/{PHOTO}/content", content_reply())
    response = client.get(f"/en/client/photos/{PHOTO}/image")
    assert response.status_code == 200
    assert response.data == IMAGE_BYTES
    assert response.mimetype == "image/jpeg"
    assert response.headers["Cache-Control"] == "private, no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert fake.calls("GET", f"/api/v1/photos/{PHOTO}/content")[0].token == "t" * 43


def test_image_route_without_a_session_is_not_found_and_calls_nothing(client: FlaskClient, fake: FakeTransport) -> None:
    response = client.get(f"/en/client/photos/{PHOTO}/image")
    assert response.status_code == 404
    assert fake.sent == []


def test_image_route_refuses_a_malformed_photo_id_before_any_call(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    before = len(fake.sent)
    assert client.get("/en/client/photos/not-a-uuid/image").status_code == 404
    assert len(fake.sent) == before


@pytest.mark.ac("AC-23")
def test_image_of_a_photo_the_client_cannot_see_is_not_found(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", f"/api/v1/photos/{PHOTO}/content", replying(error_reply(403, "ACCESS_DENIED")))
    assert client.get(f"/en/client/photos/{PHOTO}/image").status_code == 404


def test_malformed_content_from_the_api_is_an_unavailable_page(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    bad = {"contentBase64": "!!! not base64 !!!", "contentType": "image/jpeg"}
    fake.on("GET", f"/api/v1/photos/{PHOTO}/content", replying(json_reply(200, bad)))
    assert client.get(f"/en/client/photos/{PHOTO}/image").status_code == 503


def test_a_content_type_that_is_not_an_image_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    bad = {"contentBase64": base64.b64encode(b"<html>").decode("ascii"), "contentType": "text/html"}
    fake.on("GET", f"/api/v1/photos/{PHOTO}/content", replying(json_reply(200, bad)))
    assert client.get(f"/en/client/photos/{PHOTO}/image").status_code == 503


def like(client: FlaskClient, value: str, token: str | None = None) -> object:
    csrf = token if token is not None else form_token(client, "/en/sign-in")
    return client.post(
        f"/en/client/photos/{PHOTO}/likes",
        data={"csrf_token": csrf, "liked": value},
        headers={"Origin": TEST_ORIGIN},
    )


@pytest.mark.ac("AC-21", "BR-11")
def test_liking_sends_put_with_the_token_and_returns_to_the_photo(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("PUT", f"/api/v1/photos/{PHOTO}/likes/me", replying(json_reply(201, {"photoId": PHOTO, "liked": True})))
    response = like(client, "true")
    assert response.status_code == 303
    assert response.headers["Location"].endswith(f"/en/client#photo-{PHOTO}")
    sent = fake.calls("PUT", f"/api/v1/photos/{PHOTO}/likes/me")[0]
    assert sent.token == "t" * 43
    assert sent.body is None


@pytest.mark.ac("AC-21")
def test_unliking_sends_delete(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("DELETE", f"/api/v1/photos/{PHOTO}/likes/me", replying(json_reply(200, {"photoId": PHOTO, "liked": False})))
    response = like(client, "false")
    assert response.status_code == 303
    assert len(fake.calls("DELETE", f"/api/v1/photos/{PHOTO}/likes/me")) == 1


def test_a_like_value_other_than_true_or_false_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    assert like(client, "maybe").status_code == 400
    assert fake.calls("PUT", f"/api/v1/photos/{PHOTO}/likes/me") == []


def test_a_like_without_the_csrf_token_is_refused(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    response = client.post(f"/en/client/photos/{PHOTO}/likes", data={"liked": "true"}, headers={"Origin": TEST_ORIGIN})
    assert response.status_code == 403
    assert fake.calls("PUT", f"/api/v1/photos/{PHOTO}/likes/me") == []


@pytest.mark.ac("AC-23")
def test_liking_a_photo_that_is_no_longer_visible_shows_not_available(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("PUT", f"/api/v1/photos/{PHOTO}/likes/me", replying(error_reply(404, "PHOTO_NOT_FOUND")))
    response = like(client, "true")
    assert response.status_code == 404
    assert "This photo is not available." in body_text(response)


def test_a_rejected_token_during_a_like_ends_the_session(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("PUT", f"/api/v1/photos/{PHOTO}/likes/me", replying(error_reply(401, "AUTHENTICATION_FAILED")))
    response = like(client, "true")
    assert response.headers["Location"].endswith("/en/sign-in")
    assert client.get("/en/client").headers["Location"].endswith("/en/sign-in")
