"""Shared fixtures: settings with fast hashing parameters, a fake clock and a live HTTP server."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from flask import Flask

from app.config import Settings
from app.factory import create_application
from tests.support import TEST_SEED_PASSWORD, ApiClient, running_server


@dataclass
class FakeClock:
    """Injected as the service clock so that expiry and dates are deterministic. No sleeping."""

    current: datetime

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: int) -> None:
        self.current += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime(2026, 11, 11, 12, 0, 0, tzinfo=UTC))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # Reduced Argon2 cost keeps the suite fast. The production defaults are checked in tests/unit/test_config.py.
    return Settings(
        app_env="development",
        db_path=tmp_path / "user-service.sqlite3",
        host="127.0.0.1",
        port=0,
        seed_admin_password=TEST_SEED_PASSWORD,
        token_ttl_seconds=28800,
        argon2_memory_kib=8192,
        argon2_time_cost=1,
        argon2_parallelism=1,
        hash_workers=2,
        sqlite_busy_timeout_ms=5000,
    )


@pytest.fixture
def application(settings: Settings, clock: FakeClock) -> Flask:
    return create_application(settings, clock)


@pytest.fixture
def api(application: Flask) -> Iterator[ApiClient]:
    """A live server (Waitress, as in production) on an ephemeral port, serving the application."""
    with running_server(application) as server:
        yield ApiClient("127.0.0.1", server.effective_port)
