"""POST /api/v1/user-lookups: ADMIN exact e-mail lookup.

REQ-001 BR-56 to BR-62 and AC-94 to AC-101; ADR-0012; design section 5.10.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from tests.api.conftest import Member, assert_no_secret_material
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    ApiResponse,
    count_tokens,
    login,
    read_user_row,
)

LOOKUP_PATH = "/api/v1/user-lookups"
LOOKUP_LOGGER = "user_service.lookups"
UNREGISTERED_EMAIL = "nobody@example.com"
MALFORMED_EMAIL = "not-an-email"
ADMIN_PROFILE_KEYS = {
    "id",
    "email",
    "firstName",
    "lastName",
    "dateOfBirth",
    "phoneNumber",
    "role",
    "accountStatus",
    "failedLoginAttempts",
    "createdAt",
}


def lookup(api: ApiClient, token: str | None, email: str, **kwargs: Any) -> ApiResponse:
    """POST the e-mail in the request body, as the contract requires."""
    return api.post(LOOKUP_PATH, body={"email": email}, token=token, **kwargs)


def error_without_request_id(response: ApiResponse) -> dict[str, Any]:
    """The error object of a response, without its per-request requestId (the only field that may differ)."""
    error: dict[str, Any] = dict(response.json["error"])
    error.pop("requestId")
    return error


def lookup_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == LOOKUP_LOGGER]


def all_log_text(caplog: pytest.LogCaptureFixture) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)


@pytest.mark.ac("AC-94", "BR-56", "BR-57", "BR-8")
def test_admin_finds_the_account_by_exact_email_with_the_full_admin_profile(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    response = lookup(api, admin_token, VALID_EMAIL)
    assert response.status == 200
    assert set(response.json) == ADMIN_PROFILE_KEYS
    assert response.json["id"] == member.id
    assert response.json["email"] == VALID_EMAIL
    assert response.json["firstName"] == "Ann"
    assert response.json["lastName"] == "Example"
    assert response.json["dateOfBirth"] == "1990-05-17"
    assert response.json["role"] == "USER"
    assert response.json["accountStatus"] == "ACTIVE"
    assert response.json["failedLoginAttempts"] == 0
    assert "createdAt" in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-94", "BR-56")
def test_the_lookup_returns_a_single_object_not_a_list(api: ApiClient, admin_token: str, member: Member) -> None:
    body = lookup(api, admin_token, VALID_EMAIL).json
    assert isinstance(body, dict)
    assert body["id"] == member.id


@pytest.mark.ac("AC-95", "BR-58")
def test_an_unregistered_email_gives_404_user_not_found_without_the_email(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    response = lookup(api, admin_token, UNREGISTERED_EMAIL)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"
    assert UNREGISTERED_EMAIL.encode() not in response.raw
    assert "id" not in response.json
    assert response.json["error"]["requestId"]


@pytest.mark.ac("AC-96", "BR-60", "BR-7")
def test_a_case_only_difference_finds_the_account(api: ApiClient, admin_token: str, member: Member) -> None:
    response = lookup(api, admin_token, "ANN@EXAMPLE.COM")
    assert response.status == 200
    assert response.json["id"] == member.id


@pytest.mark.ac("BR-56")
def test_surrounding_spaces_are_trimmed_before_matching(api: ApiClient, admin_token: str, member: Member) -> None:
    response = lookup(api, admin_token, "  ann@example.com \t")
    assert response.status == 200
    assert response.json["id"] == member.id


@pytest.mark.ac("AC-97", "BR-56", "BR-58")
@pytest.mark.parametrize(
    "partial",
    [
        "ann@example",  # prefix of the domain
        "ann",  # local part only
        "nn@example.com",  # suffix of the local part
        "example.com",  # domain only
        "@example.com",  # empty local part
        "ann@example.co",  # prefix of the domain with a dot
        "ann@example.com.au",  # stored address followed by more text
        "%@example.com",  # LIKE wildcard, must not match
        "a_n@example.com",  # LIKE single-character wildcard, must not match
        "ann@%",  # LIKE wildcard in the domain
        "%",
        "_",
        "",
        "   ",
    ],
)
def test_a_partial_email_or_a_wildcard_gives_404(
    api: ApiClient, admin_token: str, member: Member, partial: str
) -> None:
    response = lookup(api, admin_token, partial)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"
    assert "id" not in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-97", "BR-58")
def test_a_partial_email_gives_the_same_404_body_as_an_unknown_address(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    unknown = lookup(api, admin_token, UNREGISTERED_EMAIL)
    partial = lookup(api, admin_token, "ann@example")
    assert unknown.status == partial.status == 404
    assert error_without_request_id(partial) == error_without_request_id(unknown)


@pytest.mark.ac("AC-97", "BR-56", "BR-58")
@pytest.mark.parametrize(
    "malformed",
    [
        "",
        "   ",
        "ann",
        "ann@example",
        "ann smith@example.com",  # a space inside the value
        "a" * 250 + "@example.com",  # 262 characters after trimming, over the 254 limit
    ],
)
def test_a_malformed_string_gives_the_unknown_address_404_body_and_never_400(
    api: ApiClient, admin_token: str, member: Member, malformed: str
) -> None:
    """Plan 2.9, OQ-096 a: each value that cannot be an e-mail address is a 404 with the unknown-address body."""
    unknown = lookup(api, admin_token, UNREGISTERED_EMAIL)
    response = lookup(api, admin_token, malformed)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"
    assert error_without_request_id(response) == error_without_request_id(unknown)


@pytest.mark.ac("AC-97", "BR-56")
def test_a_partial_email_does_not_find_the_account_even_when_the_rest_matches(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    assert lookup(api, admin_token, "ann@example").status == 404
    assert lookup(api, admin_token, "ann@example.com").status == 200


@pytest.mark.ac("AC-98", "BR-56")
def test_an_email_only_in_the_query_string_is_not_a_lookup(api: ApiClient, admin_token: str, member: Member) -> None:
    response = api.post(f"{LOOKUP_PATH}?email=ann%40example.com", body={}, token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details == [
        {"field": "email", "code": "REQUIRED", "message": "email is required."},
    ]
    assert_no_secret_material(response.raw, VALID_PASSWORD)
    assert b"ann@example.com" not in response.raw
    assert b"Example" not in response.raw


@pytest.mark.ac("AC-98", "BR-56")
def test_an_email_only_in_the_url_is_not_a_lookup(api: ApiClient, admin_token: str, member: Member) -> None:
    # No route exists for an e-mail in the path (ADR-0012 alternative C was rejected): an unmatched path is 404.
    response = api.post(f"{LOOKUP_PATH}/ann@example.com", body={}, token=admin_token)
    assert response.status == 404
    assert response.error_code == "NOT_FOUND"
    assert b"ann@example.com" not in response.raw
    assert b"Example" not in response.raw


@pytest.mark.ac("AC-99", "BR-59", "BR-56")
def test_a_user_token_gets_the_same_403_for_registered_unregistered_and_malformed_values(
    api: ApiClient, member: Member
) -> None:
    responses = [lookup(api, member.token, value) for value in (VALID_EMAIL, UNREGISTERED_EMAIL, MALFORMED_EMAIL)]
    assert [response.status for response in responses] == [403, 403, 403]
    assert {response.error_code for response in responses} == {"ACCESS_DENIED"}
    first = error_without_request_id(responses[0])
    assert error_without_request_id(responses[1]) == first
    assert error_without_request_id(responses[2]) == first
    for response in responses:
        assert_no_secret_material(response.raw, VALID_PASSWORD)
        assert b"Example" not in response.raw


@pytest.mark.ac("AC-99", "BR-59")
def test_a_user_token_gets_403_before_the_body_is_checked(api: ApiClient, member: Member) -> None:
    assert lookup(api, member.token, MALFORMED_EMAIL).status == 403
    assert api.post(LOOKUP_PATH, raw=b"{not json", token=member.token).status == 403
    assert api.post(LOOKUP_PATH, body={}, token=member.token).status == 403


@pytest.mark.ac("AC-100", "BR-59")
def test_an_anonymous_caller_gets_401_for_registered_unregistered_and_malformed_values(
    api: ApiClient, member: Member
) -> None:
    responses = [lookup(api, None, value) for value in (VALID_EMAIL, UNREGISTERED_EMAIL, MALFORMED_EMAIL)]
    assert [response.status for response in responses] == [401, 401, 401]
    assert {response.error_code for response in responses} == {"AUTHENTICATION_REQUIRED"}
    first = error_without_request_id(responses[0])
    assert error_without_request_id(responses[1]) == first
    assert error_without_request_id(responses[2]) == first
    for response in responses:
        assert b"Example" not in response.raw


@pytest.mark.ac("AC-100", "BR-59", "ADR-0003")
def test_an_invalid_or_blocked_token_gets_401_authentication_failed(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    assert lookup(api, "not-a-real-token", VALID_EMAIL).error_code == "AUTHENTICATION_FAILED"
    blocked = api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token)
    assert blocked.status == 200
    response = lookup(api, member.token, VALID_EMAIL)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"


@pytest.mark.ac("BR-59", "ADR-0012")
def test_a_user_with_a_text_plain_body_gets_403_not_415(api: ApiClient, member: Member) -> None:
    response = api.post(LOOKUP_PATH, raw=b"email=ann@example.com", content_type="text/plain", token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"


@pytest.mark.ac("BR-59", "ADR-0012")
def test_an_anonymous_caller_with_a_text_plain_body_gets_401(api: ApiClient) -> None:
    response = api.post(LOOKUP_PATH, raw=b"email=ann@example.com", content_type="text/plain")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"


@pytest.mark.ac("BR-59", "ADR-0012")
def test_an_admin_with_a_non_json_body_gets_415_after_authentication(api: ApiClient, admin_token: str) -> None:
    response = api.post(LOOKUP_PATH, raw=b"email=ann@example.com", content_type="text/plain", token=admin_token)
    assert response.status == 415
    assert response.error_code == "UNSUPPORTED_MEDIA_TYPE"
    assert b"ann@example.com" not in response.raw


@pytest.mark.ac("BR-56", "ADR-0012")
def test_a_missing_email_gives_400_naming_the_field_only(api: ApiClient, admin_token: str) -> None:
    response = api.post(LOOKUP_PATH, body={"role": "ADMIN"}, token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details == [{"field": "email", "code": "REQUIRED", "message": "email is required."}]


@pytest.mark.ac("BR-56", "ADR-0012")
def test_a_null_or_non_string_email_gives_400_without_echoing_the_value(api: ApiClient, admin_token: str) -> None:
    null_value = api.post(LOOKUP_PATH, body={"email": None}, token=admin_token)
    assert null_value.status == 400
    assert null_value.error_details[0]["code"] == "REQUIRED"
    number = api.post(LOOKUP_PATH, body={"email": 4242424242}, token=admin_token)
    assert number.status == 400
    assert number.error_details == [{"field": "email", "code": "INVALID", "message": "email must be a string."}]
    assert b"4242424242" not in number.raw


@pytest.mark.ac("BR-56", "ADR-0012")
def test_a_malformed_json_body_gives_400_without_echoing_the_value(api: ApiClient, admin_token: str) -> None:
    response = api.post(LOOKUP_PATH, raw=b'{"email": "ann@example.com"', token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert b"ann@example.com" not in response.raw


@pytest.mark.ac("BR-56", "ADR-0012")
def test_a_json_body_that_is_not_an_object_gives_400(api: ApiClient, admin_token: str) -> None:
    response = api.post(LOOKUP_PATH, raw=b'["ann@example.com"]', token=admin_token)
    assert response.status == 400
    assert response.error_details[0]["field"] == "body"
    assert b"ann@example.com" not in response.raw


@pytest.mark.ac("BR-56", "AC-94")
def test_an_empty_request_body_gives_400(api: ApiClient, admin_token: str) -> None:
    response = api.post(LOOKUP_PATH, raw=b"", token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"


@pytest.mark.ac("BR-56", "AC-94")
def test_unknown_body_fields_are_ignored_and_the_lookup_still_runs(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    response = api.post(LOOKUP_PATH, body={"email": VALID_EMAIL, "role": "USER"}, token=admin_token)
    assert response.status == 200
    assert response.json["id"] == member.id


@pytest.mark.ac("BR-56", "ADR-0012")
@pytest.mark.parametrize("method", ["GET", "PUT", "PATCH", "DELETE"])
def test_other_methods_on_the_lookup_path_get_405_with_allow_post(
    api: ApiClient, admin_token: str, method: str
) -> None:
    response = api.call(method, LOOKUP_PATH, token=admin_token)
    assert response.status == 405
    assert response.headers["allow"] == "POST"
    assert response.error_code == "METHOD_NOT_ALLOWED"


@pytest.mark.ac("BR-56", "ADR-0012")
def test_an_unauthenticated_method_on_the_lookup_path_gets_405_before_authentication(api: ApiClient) -> None:
    response = api.call("GET", LOOKUP_PATH)
    assert response.status == 405
    assert response.headers["allow"] == "POST"


@pytest.mark.ac("BR-56", "BR-61")
def test_a_successful_lookup_changes_no_state(api: ApiClient, admin_token: str, member: Member, db_path: Path) -> None:
    assert login(api, VALID_EMAIL, "wrong-but-valid-1!").status == 401  # one failed attempt on the stored account
    before_row = read_user_row(db_path, VALID_EMAIL)
    before_tokens = count_tokens(db_path)
    assert before_row["failed_login_attempts"] == 1
    assert lookup(api, admin_token, VALID_EMAIL).status == 200
    assert lookup(api, admin_token, UNREGISTERED_EMAIL).status == 404
    assert lookup(api, admin_token, "ann@example").status == 404
    assert read_user_row(db_path, VALID_EMAIL) == before_row
    assert count_tokens(db_path) == before_tokens


@pytest.mark.ac("AC-94", "BR-23")
def test_an_admin_finds_a_blocked_account_with_its_status(api: ApiClient, admin_token: str, member: Member) -> None:
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    response = lookup(api, admin_token, VALID_EMAIL)
    assert response.status == 200
    assert response.json["accountStatus"] == "BLOCKED"


@pytest.mark.ac("AC-94", "ADR-0011", "BR-53")
def test_a_deleted_account_is_not_found(api: ApiClient, admin_token: str, member: Member) -> None:
    assert api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token).status == 200
    response = lookup(api, admin_token, VALID_EMAIL)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("AC-94", "BR-56")
def test_an_admin_can_look_up_its_own_address(api: ApiClient, admin_token: str) -> None:
    response = lookup(api, admin_token, SEED_ADMIN_EMAIL)
    assert response.status == 200
    assert response.json["role"] == "ADMIN"
    assert TEST_SEED_PASSWORD.encode() not in response.raw


@pytest.mark.ac("BR-62", "BR-43", "AC-54", "ADR-0016")
def test_the_support_path_lookup_then_password_reset_keeps_the_registrant_tokens_valid(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    # ADR-0016 decision 2: the ADMIN reset ends no token. The registrant's earlier token still authenticates.
    found = lookup(api, admin_token, "ANN@example.com")
    assert found.status == 200
    reset = api.put(
        f"/api/v1/users/{found.json['id']}/password",
        body={"newPassword": "Newp4!"},
        token=admin_token,
    )
    assert reset.status == 200
    assert api.get("/api/v1/users/me", token=member.token).status == 200
    assert login(api, VALID_EMAIL, "Newp4!").status == 200


@pytest.mark.ac("AC-94", "BR-56", "ADR-0012")
def test_the_found_response_carries_cache_control_no_store(api: ApiClient, admin_token: str, member: Member) -> None:
    found = lookup(api, admin_token, VALID_EMAIL)
    assert found.status == 200
    assert found.headers["cache-control"] == "no-store"
    assert found.headers["content-type"].startswith("application/json")
    assert found.headers["x-request-id"]


@pytest.mark.ac("BR-61", "AC-101")
def test_a_found_lookup_logs_the_admin_id_outcome_and_request_id_but_not_the_email(
    api: ApiClient, admin_token: str, member: Member, caplog: pytest.LogCaptureFixture
) -> None:
    admin_id = read_admin_id(api, admin_token)
    caplog.set_level(logging.INFO)
    caplog.clear()
    response = api.post(
        LOOKUP_PATH,
        body={"email": VALID_EMAIL},
        token=admin_token,
        headers={"X-Request-ID": "lookup-req-found-1"},
    )
    assert response.status == 200
    messages = lookup_messages(caplog)
    assert len(messages) == 1
    assert f"admin_user_id={admin_id}" in messages[0]
    assert "outcome=found" in messages[0]
    assert "status=200" in messages[0]
    assert "request_id=lookup-req-found-1" in messages[0]
    assert_no_log_leak(caplog, VALID_EMAIL, member, response)


@pytest.mark.ac("BR-61", "AC-101")
def test_a_not_found_lookup_logs_the_outcome_but_not_the_email(
    api: ApiClient, admin_token: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    caplog.clear()
    response = api.post(LOOKUP_PATH, body={"email": UNREGISTERED_EMAIL}, token=admin_token)
    assert response.status == 404
    messages = lookup_messages(caplog)
    assert len(messages) == 1
    assert "outcome=not_found" in messages[0]
    assert "status=404" in messages[0]
    assert UNREGISTERED_EMAIL not in all_log_text(caplog)
    assert response.raw.decode() not in all_log_text(caplog)


@pytest.mark.ac("BR-61", "AC-101")
def test_a_refused_admin_request_is_logged_without_the_body_or_the_email(
    api: ApiClient, admin_token: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    caplog.clear()
    response = api.post(LOOKUP_PATH, raw=b'{"email": "ann@example.com"', token=admin_token)
    assert response.status == 400
    messages = lookup_messages(caplog)
    assert len(messages) == 1
    assert "outcome=refused" in messages[0]
    assert "status=400" in messages[0]
    assert "ann@example.com" not in all_log_text(caplog)


@pytest.mark.ac("BR-61", "BR-59")
def test_refused_user_and_anonymous_lookups_are_not_logged_and_never_log_the_email(
    api: ApiClient, member: Member, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    caplog.clear()
    assert lookup(api, member.token, VALID_EMAIL).status == 403
    assert lookup(api, None, VALID_EMAIL).status == 401
    assert lookup_messages(caplog) == []
    assert VALID_EMAIL not in all_log_text(caplog)


def read_admin_id(api: ApiClient, admin_token: str) -> str:
    response = api.get("/api/v1/users/me", token=admin_token)
    assert response.status == 200
    admin_id: str = response.json["id"]
    return admin_id


def assert_no_log_leak(caplog: pytest.LogCaptureFixture, email: str, member: Member, response: ApiResponse) -> None:
    """No log record contains the e-mail (any case), the profile values or the response body (Q6, AC-101)."""
    text = all_log_text(caplog)
    assert email.lower() not in text.lower()
    assert member.email.lower() not in text.lower()
    assert "Example" not in text
    assert "1990-05-17" not in text
    assert response.raw.decode("utf-8") not in text
