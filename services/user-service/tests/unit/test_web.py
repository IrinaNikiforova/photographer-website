"""Unit tests for request helpers: bearer tokens, JSON bodies, user IDs and request IDs (ADR-0003; overview 3.2, 3.5).

Routing, status codes for unmatched requests and HEAD/OPTIONS behaviour are tested over HTTP in tests/api.
"""

from __future__ import annotations

import json

import pytest

from app.errors import ApiError, ErrorCode
from app.util import bearer_token, canonical_user_id, parse_json_object
from app.web import error_response, request_id_for


@pytest.mark.ac("ADR-0003")
def test_bearer_header_is_parsed_and_absent_header_means_no_token() -> None:
    assert bearer_token(None) is None
    assert bearer_token("Bearer abc.DEF_123") == "abc.DEF_123"
    assert bearer_token("bearer abc") == "abc"


@pytest.mark.ac("ADR-0003")
@pytest.mark.parametrize("header", ["Basic dXNlcjpwYXNz", "Bearer", "Bearer a b", "Token abc", "Bearer "])
def test_malformed_authorization_header_is_401(header: str) -> None:
    with pytest.raises(ApiError) as info:
        bearer_token(header)
    assert info.value.status == 401
    assert info.value.code is ErrorCode.AUTHENTICATION_FAILED


@pytest.mark.ac("AC-2", "AC-16")
def test_malformed_json_and_non_object_bodies_are_400() -> None:
    for raw in (b"{not json", b"[1, 2]", b'"text"', b"\xff\xfe", b""):
        with pytest.raises(ApiError) as info:
            parse_json_object(raw)
        assert info.value.status == 400
        assert info.value.code is ErrorCode.VALIDATION_FAILED


@pytest.mark.ac("BR-21", "ADR-0001", "design 5.8")
def test_user_id_must_be_the_canonical_hyphenated_uuid_form() -> None:
    assert canonical_user_id("0F8FAD5B-D9CB-469F-A165-70867728950E") == "0f8fad5b-d9cb-469f-a165-70867728950e"
    for value in (
        "not-a-uuid",
        "0f8fad5bd9cb469fa16570867728950e",  # unhyphenated
        "{0f8fad5b-d9cb-469f-a165-70867728950e}",  # braces
        "urn:uuid:0f8fad5b-d9cb-469f-a165-70867728950e",
        "0f8fad5b-d9cb-469f-a165-70867728950",  # too short
        "me",
    ):
        assert canonical_user_id(value) is None, value


@pytest.mark.ac("overview 3.5")
def test_error_response_carries_the_error_headers_and_request_id() -> None:
    err = ApiError(405, ErrorCode.METHOD_NOT_ALLOWED, "Method not allowed.", headers={"Allow": "GET"})
    response = error_response(err, "req-1")
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET"
    assert response.headers["X-Request-ID"] == "req-1"
    assert response.headers["Content-Type"] == "application/json; charset=utf-8"
    assert json.loads(response.get_data())["error"]["requestId"] == "req-1"


@pytest.mark.ac("overview 3.5")
@pytest.mark.parametrize("value", ["abc-123", "trace.id_9", "A" * 128])
def test_well_formed_client_request_ids_are_echoed(value: str) -> None:
    assert request_id_for(value) == value


@pytest.mark.ac("overview 3.5")
@pytest.mark.parametrize("value", ["bad id", "line\nbreak", "x" * 129, "trailing\n", "", "ümlaut"])
def test_malformed_client_request_ids_are_replaced(value: str) -> None:
    generated = request_id_for(value)
    assert generated != value
    assert len(generated) == 36  # a UUID
