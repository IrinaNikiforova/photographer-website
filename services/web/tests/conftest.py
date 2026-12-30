"""Shared fixtures: settings, a controllable clock, the fake upstream transport and the Flask test client."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.config import Settings
from app.factory import create_app
from tests.support import FakeClock, FakeTransport

TEST_SECRET_KEY = "test-secret-key-that-is-long-enough-0123456789"


@pytest.fixture
def settings() -> Settings:
    # cookie_secure is off so that the Flask test client stores cookies over plain http. The default (on) is tested
    # in tests/unit/test_config.py and in the cookie tests of tests/api.
    return Settings(
        app_env="development",
        host="127.0.0.1",
        port=8004,
        secret_key=TEST_SECRET_KEY,
        secret_key_generated=False,
        cookie_secure=False,
        user_service_url="http://user-service.test:8001",
        photo_service_url="http://photo-service.test:8002",
        catalog_booking_service_url="http://catalog-service.test:8003",
        session_max_entries=100,
        log_level="INFO",
    )


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def app(settings: Settings, fake: FakeTransport, clock: FakeClock) -> Flask:
    application = create_app(settings, transport=fake, clock=clock)
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app: Flask) -> Iterator[FlaskClient]:
    with app.test_client() as test_client:
        yield test_client
