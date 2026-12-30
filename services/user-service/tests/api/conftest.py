"""Fixtures for the API tests: the seed admin token, a registered member and the database path."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.config import Settings
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    token_for,
    user_payload,
)


@dataclass(frozen=True)
class Member:
    id: str
    email: str
    password: str
    token: str


@pytest.fixture
def db_path(settings: Settings) -> Path:
    return settings.db_path


@pytest.fixture
def admin_token(api: ApiClient) -> str:
    return token_for(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)


@pytest.fixture
def register_member(api: ApiClient) -> Callable[..., Member]:
    """Self-registers an account and logs in. Returns the id and a token."""

    def _register(email: str = VALID_EMAIL, password: str = VALID_PASSWORD, **fields: object) -> Member:
        response = api.post("/api/v1/users", body=user_payload(email=email, password=password, **fields))
        assert response.status == 201, response.raw
        token = token_for(api, email, password)
        return Member(id=response.json["id"], email=email, password=password, token=token)

    return _register


@pytest.fixture
def member(register_member: Callable[..., Member]) -> Member:
    return register_member()


@pytest.fixture
def make_admin(api: ApiClient, admin_token: str) -> Callable[..., Member]:
    """Creates an ADMIN account with the seed admin's token and logs it in. The result is a non-seed ADMIN."""

    def _make(email: str = "admin-x@example.com", password: str = VALID_PASSWORD) -> Member:
        response = api.post(
            "/api/v1/users",
            body=user_payload(email=email, password=password, role="ADMIN"),
            token=admin_token,
        )
        assert response.status == 201, response.raw
        token = token_for(api, email, password)
        return Member(id=response.json["id"], email=email, password=password, token=token)

    return _make


SECRET_MARKERS = ("$argon2", "passwordHash", "password_hash", "failed_login")


def assert_no_secret_material(raw: bytes, password: str | None = None) -> None:
    """No response may contain a password, a hash or a stored-only column name (BR-8, AC-35)."""
    text = raw.decode("utf-8")
    for marker in SECRET_MARKERS:
        assert marker not in text, f"response contains {marker!r}"
    if password is not None:
        assert password not in text, "response contains the password"
