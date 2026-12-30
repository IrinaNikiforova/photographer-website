"""Outbound calls: explicit timeouts, one retry for GET after a connection failure or 5xx, never after a timeout."""

from __future__ import annotations

import pytest

from app.upstream import (
    CONNECT_TIMEOUT_SECONDS,
    TOTAL_TIMEOUT_SECONDS,
    UpstreamClient,
    UpstreamConnectionError,
    UpstreamError,
    UpstreamTimeout,
)
from tests.support import FakeTransport, json_reply, raising, replying

BASE = "http://user-service.test:8001"


def client_for(fake: FakeTransport) -> UpstreamClient:
    return UpstreamClient("user-service", BASE, fake)


def test_every_call_carries_the_connect_and_total_timeouts() -> None:
    fake = FakeTransport()
    fake.on("GET", "/api/v1/users/me", replying(json_reply(200, {})))
    client_for(fake).call("GET", "/api/v1/users/me", token="t" * 43)
    timeouts = fake.sent[0].timeouts
    assert timeouts.connect == CONNECT_TIMEOUT_SECONDS == 1.0
    assert timeouts.total == TOTAL_TIMEOUT_SECONDS == 3.0


def test_get_is_retried_once_after_a_connection_failure() -> None:
    fake = FakeTransport()
    fake.on(
        "GET",
        "/api/v1/users/me",
        raising(UpstreamConnectionError("refused")),
        replying(json_reply(200, {"ok": True})),
    )
    reply = client_for(fake).call("GET", "/api/v1/users/me")
    assert reply.status == 200
    assert len(fake.calls("GET", "/api/v1/users/me")) == 2


def test_get_is_retried_once_after_a_5xx_and_the_second_5xx_is_returned() -> None:
    fake = FakeTransport()
    fake.on("GET", "/api/v1/users/me", replying(json_reply(503, {})))
    reply = client_for(fake).call("GET", "/api/v1/users/me")
    assert reply.status == 503
    assert len(fake.calls("GET", "/api/v1/users/me")) == 2


def test_get_is_not_retried_after_a_timeout() -> None:
    fake = FakeTransport()
    fake.on("GET", "/api/v1/users/me", raising(UpstreamTimeout("total timeout")))
    with pytest.raises(UpstreamTimeout):
        client_for(fake).call("GET", "/api/v1/users/me")
    assert len(fake.calls("GET", "/api/v1/users/me")) == 1


def test_post_is_never_retried() -> None:
    fake = FakeTransport()
    fake.on("POST", "/api/v1/sessions", raising(UpstreamConnectionError("refused")))
    with pytest.raises(UpstreamConnectionError):
        client_for(fake).call("POST", "/api/v1/sessions", json_body={"email": "a", "password": "b"})
    assert len(fake.calls("POST", "/api/v1/sessions")) == 1


def test_post_5xx_is_returned_without_retry() -> None:
    fake = FakeTransport()
    fake.on("POST", "/api/v1/sessions", replying(json_reply(500, {})))
    reply = client_for(fake).call("POST", "/api/v1/sessions", json_body={})
    assert reply.status == 500
    assert len(fake.calls("POST", "/api/v1/sessions")) == 1


def test_headers_carry_the_bearer_token_only_when_given() -> None:
    fake = FakeTransport()
    fake.on("GET", "/api/v1/photos", replying(json_reply(200, {"items": [], "nextCursor": None})))
    client_for(fake).call("GET", "/api/v1/photos", token="tok", query={"cursor": "c 1"})
    sent = fake.sent[0]
    assert sent.headers["Authorization"] == "Bearer tok"
    assert sent.headers["Accept"] == "application/json"
    assert "Content-Type" not in sent.headers
    assert sent.query == {"cursor": "c 1"}


def test_body_is_sent_as_json_with_a_json_content_type() -> None:
    fake = FakeTransport()
    fake.on("POST", "/api/v1/users", replying(json_reply(201, {})))
    client_for(fake).call("POST", "/api/v1/users", json_body={"email": "ann@example.com"})
    sent = fake.sent[0]
    assert sent.headers["Content-Type"] == "application/json"
    assert sent.body == {"email": "ann@example.com"}
    assert "Authorization" not in sent.headers


def test_reply_json_is_none_for_a_non_json_body() -> None:
    from app.upstream import ApiReply

    assert ApiReply(status=200, content_type="text/plain", body=b"<html>").json() is None
    assert ApiReply(status=200, content_type="application/json", body=b'{"a": 1}').json() == {"a": 1}


def test_upstream_errors_share_one_base_class() -> None:
    assert issubclass(UpstreamTimeout, UpstreamError)
    assert issubclass(UpstreamConnectionError, UpstreamError)
