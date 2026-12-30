"""Configuration of the web frontend, read from WEB_* environment variables (ADR-0014 decision 14, ADR-0015 D2 and D3).

Local-development defaults: port 8004 (WEB_PORT), loopback host, the three API URLs on ports 8001 to 8003,
and WEB_COOKIE_SECURE=true. WEB_SECRET_KEY has no default. It is generated for each process only when
WEB_APP_ENV is "development" (a local run); any other value requires it to be set.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final
from urllib.parse import urlsplit

DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 8004
DEFAULT_USER_SERVICE_URL: Final = "http://127.0.0.1:8001"
DEFAULT_PHOTO_SERVICE_URL: Final = "http://127.0.0.1:8002"
DEFAULT_CATALOG_SERVICE_URL: Final = "http://127.0.0.1:8003"
DEFAULT_COOKIE_SECURE: Final = True
DEFAULT_SESSION_MAX_ENTRIES: Final = 10_000
DEFAULT_APP_ENV: Final = "production"  # fail closed: a secret key must then be configured explicitly
APP_ENV_DEVELOPMENT: Final = "development"
DEFAULT_LOG_LEVEL: Final = "INFO"
LOG_LEVELS: Final = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
MIN_SECRET_KEY_LENGTH: Final = 32
GENERATED_SECRET_BYTES: Final = 32
TRUE_VALUES: Final = frozenset({"1", "true", "yes", "on"})
FALSE_VALUES: Final = frozenset({"0", "false", "no", "off"})


class ConfigError(RuntimeError):
    """Raised when the configuration cannot start the web frontend safely."""


@dataclass(frozen=True)
class Settings:
    app_env: str
    host: str
    port: int
    # repr=False keeps the key out of repr(settings) and out of any log line that prints the settings.
    secret_key: str = field(repr=False)
    # True when WEB_SECRET_KEY was not set and a key was generated for this process (local runs only).
    secret_key_generated: bool
    cookie_secure: bool
    user_service_url: str
    photo_service_url: str
    catalog_booking_service_url: str
    session_max_entries: int
    log_level: str


def _present(env: Mapping[str, str], name: str) -> str | None:
    """The stripped value, or None when the variable is unset or blank."""
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return None
    return raw.strip()


def _int_setting(env: Mapping[str, str], name: str, default: int, minimum: int) -> int:
    value = _present(env, name)
    if value is None:
        return default
    try:
        number = int(value)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if number < minimum:
        raise ConfigError(f"{name} must be at least {minimum}")
    return number


def _bool_setting(env: Mapping[str, str], name: str, default: bool) -> bool:
    value = _present(env, name)
    if value is None:
        return default
    lowered = value.lower()
    if lowered in TRUE_VALUES:
        return True
    if lowered in FALSE_VALUES:
        return False
    raise ConfigError(f"{name} must be true or false")


def _url_setting(env: Mapping[str, str], name: str, default: str) -> str:
    """An http or https base URL without a trailing slash. The path of the base URL is kept."""
    value = (_present(env, name) or default).rstrip("/")
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ConfigError(f"{name} must be an http or https URL with a host")
    return value


def _log_level(env: Mapping[str, str]) -> str:
    value = _present(env, "WEB_LOG_LEVEL")
    if value is None:
        return DEFAULT_LOG_LEVEL
    level = value.upper()
    if level not in LOG_LEVELS:
        raise ConfigError("WEB_LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL")
    return level


def _secret_key(env: Mapping[str, str], app_env: str) -> tuple[str, bool]:
    """Return the configured key, or a generated one when the environment is development.

    The generated key lives in process memory only. Restarting the process changes it, so CSRF tokens rendered
    before a restart are refused after it. That is acceptable for a local run.
    """
    configured = _present(env, "WEB_SECRET_KEY")
    if configured is not None:
        if len(configured) < MIN_SECRET_KEY_LENGTH:
            raise ConfigError(f"WEB_SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters")
        return configured, False
    if app_env == APP_ENV_DEVELOPMENT:
        return secrets.token_urlsafe(GENERATED_SECRET_BYTES), True
    raise ConfigError("WEB_SECRET_KEY is required unless WEB_APP_ENV=development (local runs only)")


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from the environment. Raises ConfigError on invalid configuration."""
    source: Mapping[str, str] = os.environ if env is None else env
    app_env = (_present(source, "WEB_APP_ENV") or DEFAULT_APP_ENV).lower()
    secret_key, generated = _secret_key(source, app_env)
    return Settings(
        app_env=app_env,
        host=_present(source, "WEB_HOST") or DEFAULT_HOST,
        port=_int_setting(source, "WEB_PORT", DEFAULT_PORT, minimum=0),
        secret_key=secret_key,
        secret_key_generated=generated,
        cookie_secure=_bool_setting(source, "WEB_COOKIE_SECURE", DEFAULT_COOKIE_SECURE),
        user_service_url=_url_setting(source, "WEB_USER_SERVICE_BASE_URL", DEFAULT_USER_SERVICE_URL),
        photo_service_url=_url_setting(source, "WEB_PHOTO_SERVICE_BASE_URL", DEFAULT_PHOTO_SERVICE_URL),
        catalog_booking_service_url=_url_setting(
            source, "WEB_CATALOG_BOOKING_SERVICE_BASE_URL", DEFAULT_CATALOG_SERVICE_URL
        ),
        session_max_entries=_int_setting(source, "WEB_SESSION_MAX_ENTRIES", DEFAULT_SESSION_MAX_ENTRIES, minimum=1),
        log_level=_log_level(source),
    )
