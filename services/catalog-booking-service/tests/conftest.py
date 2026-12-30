"""Shared fixtures: a per-test SQLite file, a fake user-service and the Flask test client.

Every test gets its own database file (tmp_path) and its own fake user-service, so tests do not share state.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.config import Settings
from app.factory import create_application
from tests.support import Actor, FakeUserDirectory


@pytest.fixture
def directory() -> FakeUserDirectory:
    return FakeUserDirectory()


@pytest.fixture
def admin(directory: FakeUserDirectory) -> Actor:
    return directory.add_user(role="ADMIN")


@pytest.fixture
def user(directory: FakeUserDirectory) -> Actor:
    return directory.add_user(role="USER")


@pytest.fixture
def other_user(directory: FakeUserDirectory) -> Actor:
    return directory.add_user(role="USER")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "catalog-booking-service.sqlite3"


@pytest.fixture
def app(db_path: Path, directory: FakeUserDirectory) -> Flask:
    settings = Settings.from_env({"CATALOG_BOOKING_DB_PATH": str(db_path), "LOG_LEVEL": "WARNING"})
    return create_application(settings, directory=directory)


@pytest.fixture
def client(app: Flask) -> Iterator[FlaskClient]:
    with app.test_client() as test_client:
        yield test_client
