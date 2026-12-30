"""CSRF token, Origin and Referer rule, and the browser headers (ADR-0014 decisions 6 and 7)."""

from __future__ import annotations

import pytest
from flask import Response

from app.security import apply_security_headers, csrf_token, csrf_token_matches, origin_matches

KEY = "k" * 40
SESSION = "s" * 43


def test_csrf_token_is_stable_for_a_session_and_changes_with_the_session() -> None:
    assert csrf_token(KEY, SESSION) == csrf_token(KEY, SESSION)
    assert csrf_token(KEY, SESSION) != csrf_token(KEY, "t" * 43)
    assert csrf_token(KEY, SESSION) != csrf_token("other-key-" + "x" * 30, SESSION)


def test_csrf_token_must_match_the_session_and_be_present() -> None:
    token = csrf_token(KEY, SESSION)
    assert csrf_token_matches(KEY, SESSION, token) is True
    assert csrf_token_matches(KEY, SESSION, "0" * len(token)) is False
    assert csrf_token_matches(KEY, SESSION, None) is False
    assert csrf_token_matches(KEY, None, token) is False
    assert csrf_token_matches(KEY, "t" * 43, token) is False


@pytest.mark.parametrize(
    ("origin", "referer", "expected"),
    [
        ("http://localhost", None, True),
        ("HTTP://LOCALHOST", None, True),
        ("https://localhost", None, False),
        ("http://evil.example", None, False),
        ("null", None, False),
        (None, "http://localhost/en/sign-in", True),
        (None, "http://evil.example/page", False),
        (None, None, False),
        ("http://localhost:8004", None, False),
    ],
)
def test_origin_or_referer_must_name_this_site(origin: str | None, referer: str | None, expected: bool) -> None:
    assert origin_matches(origin, referer, scheme="http", host="localhost") is expected


def test_origin_takes_precedence_over_referer() -> None:
    assert origin_matches("http://evil.example", "http://localhost/x", scheme="http", host="localhost") is False


def test_security_headers_are_set_and_no_store_is_the_default() -> None:
    response = Response("<p>x</p>", mimetype="text/html")
    apply_security_headers(response)
    assert response.headers["Content-Security-Policy"] == (
        "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert response.headers["Cache-Control"] == "no-store"


def test_existing_cache_control_is_kept() -> None:
    response = Response(b"x", mimetype="image/jpeg")
    response.headers["Cache-Control"] = "private, no-store"
    apply_security_headers(response)
    assert response.headers["Cache-Control"] == "private, no-store"
