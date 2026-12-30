"""Configuration from WEB_* variables: defaults, the secret key rule, boolean and URL parsing (ADR-0014 decision 14)."""

from __future__ import annotations

import pytest

from app.config import (
    DEFAULT_CATALOG_SERVICE_URL,
    DEFAULT_PHOTO_SERVICE_URL,
    DEFAULT_PORT,
    DEFAULT_USER_SERVICE_URL,
    ConfigError,
    load_settings,
)

KEY = "k" * 40


def test_local_defaults_use_port_8004_secure_cookies_and_the_three_api_ports() -> None:
    settings = load_settings({"WEB_SECRET_KEY": KEY})
    assert settings.port == DEFAULT_PORT == 8004
    assert settings.cookie_secure is True
    assert settings.user_service_url == DEFAULT_USER_SERVICE_URL == "http://127.0.0.1:8001"
    assert settings.photo_service_url == DEFAULT_PHOTO_SERVICE_URL == "http://127.0.0.1:8002"
    assert settings.catalog_booking_service_url == DEFAULT_CATALOG_SERVICE_URL == "http://127.0.0.1:8003"
    assert settings.secret_key_generated is False


def test_missing_secret_key_is_refused_outside_development() -> None:
    with pytest.raises(ConfigError, match="WEB_SECRET_KEY is required"):
        load_settings({})


def test_secret_key_is_generated_only_for_development_runs() -> None:
    settings = load_settings({"WEB_APP_ENV": "development"})
    assert settings.secret_key_generated is True
    assert len(settings.secret_key) >= 32
    other = load_settings({"WEB_APP_ENV": "development"})
    assert other.secret_key != settings.secret_key


def test_short_secret_key_is_refused() -> None:
    with pytest.raises(ConfigError, match="at least 32"):
        load_settings({"WEB_SECRET_KEY": "short"})


@pytest.mark.parametrize(("raw", "expected"), [("false", False), ("0", False), ("TRUE", True), ("yes", True)])
def test_cookie_secure_accepts_boolean_words(raw: str, expected: bool) -> None:
    assert load_settings({"WEB_SECRET_KEY": KEY, "WEB_COOKIE_SECURE": raw}).cookie_secure is expected


def test_cookie_secure_rejects_other_values() -> None:
    with pytest.raises(ConfigError, match="WEB_COOKIE_SECURE"):
        load_settings({"WEB_SECRET_KEY": KEY, "WEB_COOKIE_SECURE": "maybe"})


def test_port_must_be_an_integer() -> None:
    with pytest.raises(ConfigError, match="WEB_PORT must be an integer"):
        load_settings({"WEB_SECRET_KEY": KEY, "WEB_PORT": "eighty"})


def test_api_url_must_be_http_with_a_host_and_loses_its_trailing_slash() -> None:
    settings = load_settings({"WEB_SECRET_KEY": KEY, "WEB_USER_SERVICE_BASE_URL": "https://users.example:9001/"})
    assert settings.user_service_url == "https://users.example:9001"
    with pytest.raises(ConfigError, match="WEB_PHOTO_SERVICE_BASE_URL"):
        load_settings({"WEB_SECRET_KEY": KEY, "WEB_PHOTO_SERVICE_BASE_URL": "ftp://photos.example"})


def test_session_limit_must_be_positive() -> None:
    with pytest.raises(ConfigError, match="WEB_SESSION_MAX_ENTRIES"):
        load_settings({"WEB_SECRET_KEY": KEY, "WEB_SESSION_MAX_ENTRIES": "0"})


def test_log_level_is_validated() -> None:
    assert load_settings({"WEB_SECRET_KEY": KEY, "WEB_LOG_LEVEL": "debug"}).log_level == "DEBUG"
    with pytest.raises(ConfigError, match="WEB_LOG_LEVEL"):
        load_settings({"WEB_SECRET_KEY": KEY, "WEB_LOG_LEVEL": "loud"})


def test_repr_of_the_settings_does_not_show_the_secret_key() -> None:
    settings = load_settings({"WEB_SECRET_KEY": KEY})
    assert settings.secret_key == KEY
    assert KEY not in repr(settings)
