"""Unit tests for configuration defaults and validation (overview section 8; design section 8)."""

from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest

from app.config import ConfigError, Settings


def test_defaults_match_the_design_for_local_development() -> None:
    settings = Settings.from_env({})
    assert settings.db_path == Path("./data/catalog-booking-service.sqlite3")
    assert settings.user_service_base_url == "http://127.0.0.1:8001"
    assert settings.user_service_connect_timeout_s == 1.0
    assert settings.user_service_timeout_s == 3.0
    assert settings.slot_time_zone == "America/Toronto"
    assert settings.slot_opening_time == time(8)
    assert settings.slot_last_start_time == time(15)
    assert settings.port == 8003
    assert settings.sqlite_busy_timeout_ms == 5000


def test_values_are_read_from_the_environment() -> None:
    settings = Settings.from_env(
        {
            "USER_SERVICE_BASE_URL": "http://user.internal:9001",
            "USER_SERVICE_TIMEOUT_S": "2.5",
            "SLOT_LAST_START_TIME": "14:00",
            "PORT": "9100",
        }
    )
    assert settings.user_service_base_url == "http://user.internal:9001"
    assert settings.user_service_timeout_s == 2.5
    assert settings.slot_last_start_time == time(14)
    assert settings.port == 9100


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("USER_SERVICE_TIMEOUT_S", "0"),
        ("USER_SERVICE_CONNECT_TIMEOUT_S", "abc"),
        ("PORT", "70000"),
        ("SLOT_OPENING_TIME", "08:30"),
        ("SLOT_LAST_START_TIME", "25:00"),
        ("SLOT_TIME_ZONE", "Mars/Olympus"),
        ("LOG_LEVEL", "LOUD"),
        ("SQLITE_BUSY_TIMEOUT_MS", "0"),
    ],
)
def test_invalid_values_are_refused(name: str, value: str) -> None:
    with pytest.raises(ConfigError):
        Settings.from_env({name: value})


def test_opening_time_after_last_start_is_refused() -> None:
    with pytest.raises(ConfigError, match="SLOT_OPENING_TIME"):
        Settings.from_env({"SLOT_OPENING_TIME": "15:00", "SLOT_LAST_START_TIME": "08:00"})


def test_blank_values_fall_back_to_defaults() -> None:
    assert Settings.from_env({"PORT": "  ", "SLOT_TIME_ZONE": ""}).port == 8003
