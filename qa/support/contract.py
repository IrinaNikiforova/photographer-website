"""OpenAPI contract loader and response checks (ADR-0006, decisions 7 and 9).

The checks read docs/architecture/openapi/user-service.yaml. They never change it. Each check returns a list of
problems, and an empty list means the response matches. The test helpers raise AssertionError with those problems.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml

from clients.api import ApiResult
from config.settings import load_settings
from data.expected import DETAIL_CODES, LOGIN_OK, SPEC_LEVEL_RESPONSES, Expect

SPEC_RELATIVE_PATH = Path("architecture") / "openapi" / "user-service.yaml"
_UUID: re.Pattern[str] = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


@dataclass(frozen=True)
class Contract:
    """The parsed OpenAPI document."""

    doc: dict[str, Any]

    def schema(self, name: str) -> dict[str, Any]:
        return dict(self.doc["components"]["schemas"][name])

    def enum(self, schema_name: str) -> frozenset[str]:
        return frozenset(self.schema(schema_name)["enum"])

    def error_codes(self) -> frozenset[str]:
        return frozenset(
            self.doc["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"]["enum"]
        )

    def detail_codes(self) -> frozenset[str]:
        return frozenset(self.doc["components"]["schemas"]["ErrorDetail"]["properties"]["code"]["enum"])

    def operation(self, operation_id: str) -> dict[str, Any] | None:
        for path_item in self.doc["paths"].values():
            for method, operation in path_item.items():
                is_operation = method in {"get", "put", "post", "delete", "patch", "head", "options"}
                if is_operation and operation.get("operationId") == operation_id:
                    return dict(operation)
        return None


@lru_cache(maxsize=1)
def load_contract() -> Contract:
    """Load the contract once per process, from the docs directory given by the settings."""
    path = load_settings().docs_dir / SPEC_RELATIVE_PATH
    with path.open(encoding="utf-8") as handle:
        return Contract(doc=yaml.safe_load(handle))


def _object_problems(body: Any, allowed: set[str], required: set[str], label: str) -> list[str]:
    if not isinstance(body, dict):
        return [f"{label} is not a JSON object"]
    problems = [f"{label} lacks {name}" for name in sorted(required - body.keys())]
    problems += [f"{label} has unexpected field {name}" for name in sorted(body.keys() - allowed)]
    return problems


def error_body_problems(contract: Contract, result: ApiResult, expected_code: str | None) -> list[str]:
    """The standard Error body: one "error" object with code and message, and a known code."""
    content_type = result.header("content-type") or ""
    if not content_type.startswith("application/json"):
        return [f"error response is not JSON (content-type {content_type or 'missing'})"]
    try:
        body = result.json()
    except AssertionError:
        return ["error response body is not JSON"]
    problems = _object_problems(body, {"error"}, {"error"}, "error body")
    if problems or not isinstance(body, dict):
        return problems
    error = body["error"]
    schema_props = {"code", "message", "details", "requestId"}
    problems += _object_problems(error, schema_props, {"code", "message"}, "error object")
    if not isinstance(error, dict):
        return problems
    code = error.get("code")
    if code not in contract.error_codes():
        problems.append(f"error.code {code!r} is not in the Error.code enum")
    if expected_code is not None and code != expected_code:
        problems.append(f"expected error.code {expected_code}, got {code!r}")
    for detail in error.get("details", []):
        problems += _object_problems(detail, {"field", "code", "message"}, {"field", "code", "message"}, "detail")
        if isinstance(detail, dict) and detail.get("code") not in contract.detail_codes():
            problems.append(f"detail code {detail.get('code')!r} is not in the ErrorDetail.code enum")
    return problems


def response_problems(contract: Contract, result: ApiResult, expect: Expect) -> list[str]:
    """Compare one response with an expected status and, for errors, the standard Error body."""
    problems: list[str] = []
    if result.status != expect.status:
        problems.append(f"expected HTTP {expect.status}, got {result.status}")
    if expect.status >= 400:
        problems += error_body_problems(contract, result, expect.error_code)
    return problems


def assert_response(result: ApiResult, expect: Expect) -> None:
    """Raise AssertionError with every problem found. Safe to use inside a test."""
    problems = response_problems(load_contract(), result, expect)
    if problems:
        raise AssertionError(f"{result.method} {result.path}: " + "; ".join(problems))


def user_view_problems(body: Any, view: Literal["self", "admin"]) -> list[str]:
    """Check a user record against UserView (self) or AdminUserView (admin), from the contract."""
    contract = load_contract()
    name = "UserView" if view == "self" else "AdminUserView"
    schema = contract.schema(name)
    allowed = set(schema["properties"])
    required = set(schema.get("required", []))
    problems = _object_problems(body, allowed, required, f"{name} body")
    if not isinstance(body, dict):
        return problems
    if "id" in body and not (isinstance(body["id"], str) and _UUID.match(body["id"])):
        problems.append("id is not a UUID")
    if "role" in body and body["role"] not in contract.enum("Role"):
        problems.append(f"role {body['role']!r} is not in the Role enum")
    if "accountStatus" in body and body["accountStatus"] not in contract.enum("AccountStatus"):
        problems.append(f"accountStatus {body['accountStatus']!r} is not in the AccountStatus enum")
    if view == "admin" and isinstance(body.get("createdAt"), str) and not body["createdAt"].endswith("Z"):
        problems.append("createdAt is not a UTC timestamp ending in Z")
    return problems


def login_response_problems(body: Any) -> list[str]:
    """Check a login answer against LoginResponse."""
    schema = load_contract().schema("LoginResponse")
    problems = _object_problems(body, set(schema["properties"]), set(schema["required"]), "LoginResponse body")
    if not isinstance(body, dict):
        return problems
    if isinstance(body.get("accessToken"), str) and len(body["accessToken"]) < 32:
        problems.append("accessToken is shorter than 32 characters")
    if body.get("tokenType") != "Bearer":
        problems.append("tokenType is not Bearer")
    expires = body.get("expiresIn")
    if not isinstance(expires, int) or isinstance(expires, bool) or expires < 1:
        problems.append("expiresIn is not an integer of at least 1")
    return problems


def expectation_problems(contract: Contract, expectations: Iterable[Expect]) -> list[str]:
    """Check that every expected status and code is declared by the contract. Run at collection time."""
    problems: list[str] = []
    enum = contract.error_codes()
    details = contract.detail_codes()
    for expect in expectations:
        if expect.operation_id.startswith("spec:"):
            declared = SPEC_LEVEL_RESPONSES.get(expect.operation_id)
            if declared != (expect.status, expect.error_code):
                problems.append(f"{expect.operation_id}: not in SPEC_LEVEL_RESPONSES as expected")
        else:
            operation = contract.operation(expect.operation_id)
            if operation is None:
                problems.append(f"operationId {expect.operation_id} is not in the contract")
                continue
            if str(expect.status) not in {str(key) for key in operation.get("responses", {})}:
                problems.append(f"{expect.operation_id} does not declare HTTP {expect.status}")
        if expect.error_code is not None and expect.error_code not in enum:
            problems.append(f"{expect.operation_id}: error code {expect.error_code} is not in the Error.code enum")
    for code in DETAIL_CODES:
        if code not in details:
            problems.append(f"detail code {code} is not in the ErrorDetail.code enum")
    return problems


def assert_user_view(body: Any, view: Literal["self", "admin"]) -> None:
    """Raise AssertionError unless the body is a valid self view (USER caller) or admin view (ADMIN caller)."""
    problems = user_view_problems(body, view)
    if problems:
        raise AssertionError("user record does not match the contract: " + "; ".join(problems))


def assert_login_ok(result: ApiResult) -> str:
    """Check a login answer (200, LoginResponse) and return the access token."""
    assert_response(result, LOGIN_OK)
    problems = login_response_problems(result.json())
    if problems:
        raise AssertionError("login response does not match the contract: " + "; ".join(problems))
    token: str = result.json()["accessToken"]
    return token
