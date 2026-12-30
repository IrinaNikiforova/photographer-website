"""Unit tests for configuration from environment variables (photo-service design 7; overview 8)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import ConfigError, load_settings


def test_defaults_are_local_development_values() -> None:
    settings = load_settings({})
    assert settings.db_path == Path("./data/photo-service.sqlite3")
    assert settings.storage_dir == Path("./data/photos")
    assert settings.user_service_base_url == "http://127.0.0.1:8001"
    assert settings.user_service_connect_timeout_s == 1.0
    assert settings.user_service_timeout_s == 3.0
    assert settings.upload_workers == 2
    assert settings.port == 8002
    assert settings.host == "127.0.0.1"
    assert settings.sqlite_busy_timeout_ms == 5000
    assert settings.log_level == "INFO"


def test_blank_values_fall_back_to_defaults() -> None:
    settings = load_settings({"PORT": " ", "USER_SERVICE_BASE_URL": ""})
    assert settings.port == 8002
    assert settings.user_service_base_url == "http://127.0.0.1:8001"


def test_environment_overrides_are_read() -> None:
    settings = load_settings(
        {
            "PHOTO_SERVICE_DB_PATH": "/var/lib/photo/db.sqlite3",
            "PHOTO_STORAGE_DIR": "/var/lib/photo/files",
            "USER_SERVICE_BASE_URL": "http://user.internal:9000/",
            "USER_SERVICE_CONNECT_TIMEOUT_S": "0.5",
            "USER_SERVICE_TIMEOUT_S": "2.5",
            "PHOTO_UPLOAD_WORKERS": "4",
            "LOG_LEVEL": "debug",
        }
    )
    assert settings.db_path == Path("/var/lib/photo/db.sqlite3")
    assert settings.storage_dir == Path("/var/lib/photo/files")
    assert settings.user_service_base_url == "http://user.internal:9000"
    assert settings.user_service_connect_timeout_s == 0.5
    assert settings.user_service_timeout_s == 2.5
    assert settings.upload_workers == 4
    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("PORT", "eighty", "PORT must be an integer"),
        ("PHOTO_UPLOAD_WORKERS", "0", "PHOTO_UPLOAD_WORKERS must be at least 1"),
        ("USER_SERVICE_TIMEOUT_S", "0", "USER_SERVICE_TIMEOUT_S must be greater than 0"),
        ("USER_SERVICE_TIMEOUT_S", "slow", "USER_SERVICE_TIMEOUT_S must be a number"),
        ("USER_SERVICE_BASE_URL", "https://user.internal", "USER_SERVICE_BASE_URL must be an http URL"),
        ("USER_SERVICE_BASE_URL", "http://user.internal/api", "USER_SERVICE_BASE_URL must be an http URL"),
        ("LOG_LEVEL", "LOUD", "LOG_LEVEL must be one of"),
    ],
)
def test_invalid_value_is_a_configuration_error(name: str, value: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_settings({name: value})


def test_connect_timeout_may_not_exceed_the_total_timeout() -> None:
    with pytest.raises(ConfigError, match="must not be greater"):
        load_settings({"USER_SERVICE_CONNECT_TIMEOUT_S": "4", "USER_SERVICE_TIMEOUT_S": "3"})
