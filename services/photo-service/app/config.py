"""Service configuration, read from environment variables.

Variable names follow docs/architecture/services/photo-service.md section 7 and overview section 8.
Local-development defaults are used when a variable is unset or blank.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

DEFAULT_DB_PATH: Final = "./data/photo-service.sqlite3"
DEFAULT_STORAGE_DIR: Final = "./data/photos"
DEFAULT_USER_SERVICE_BASE_URL: Final = "http://127.0.0.1:8001"
DEFAULT_CONNECT_TIMEOUT_S: Final = 1.0
DEFAULT_TIMEOUT_S: Final = 3.0
DEFAULT_UPLOAD_WORKERS: Final = 2
DEFAULT_PORT: Final = 8002
DEFAULT_LOG_LEVEL: Final = "INFO"
DEFAULT_BUSY_TIMEOUT_MS: Final = 5000
LOG_LEVELS: Final = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


class ConfigError(RuntimeError):
    """Raised when the configuration cannot start the service safely."""


@dataclass(frozen=True)
class Settings:
    db_path: Path
    storage_dir: Path
    host: str
    port: int
    user_service_base_url: str
    user_service_connect_timeout_s: float
    user_service_timeout_s: float
    upload_workers: int
    sqlite_busy_timeout_ms: int
    log_level: str


def _present(env: Mapping[str, str], name: str) -> str | None:
    """The stripped value, or None when the variable is unset or blank."""
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return None
    return raw.strip()


def _int_setting(env: Mapping[str, str], name: str, default: int, minimum: int = 1) -> int:
    value = _present(env, name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if parsed < minimum:
        raise ConfigError(f"{name} must be at least {minimum}")
    return parsed


def _float_setting(env: Mapping[str, str], name: str, default: float) -> float:
    value = _present(env, name)
    if value is None:
        return default
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if not parsed > 0:
        raise ConfigError(f"{name} must be greater than 0")
    return parsed


def _base_url(env: Mapping[str, str], name: str, default: str) -> str:
    value = _present(env, name) or default
    parts = urlsplit(value)
    if parts.scheme != "http" or not parts.hostname or parts.path not in ("", "/") or parts.query:
        raise ConfigError(f"{name} must be an http URL with a host and no path, for example {default}")
    return value.rstrip("/")


def _log_level(env: Mapping[str, str]) -> str:
    value = _present(env, "LOG_LEVEL")
    if value is None:
        return DEFAULT_LOG_LEVEL
    level = value.upper()
    if level not in LOG_LEVELS:
        raise ConfigError("LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL")
    return level


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from the environment. Raises ConfigError for an invalid value."""
    source: Mapping[str, str] = os.environ if env is None else env
    connect_timeout = _float_setting(source, "USER_SERVICE_CONNECT_TIMEOUT_S", DEFAULT_CONNECT_TIMEOUT_S)
    total_timeout = _float_setting(source, "USER_SERVICE_TIMEOUT_S", DEFAULT_TIMEOUT_S)
    if connect_timeout > total_timeout:
        raise ConfigError("USER_SERVICE_CONNECT_TIMEOUT_S must not be greater than USER_SERVICE_TIMEOUT_S")
    return Settings(
        db_path=Path(_present(source, "PHOTO_SERVICE_DB_PATH") or DEFAULT_DB_PATH),
        storage_dir=Path(_present(source, "PHOTO_STORAGE_DIR") or DEFAULT_STORAGE_DIR),
        host=_present(source, "HOST") or "127.0.0.1",
        port=_int_setting(source, "PORT", DEFAULT_PORT, minimum=0),
        user_service_base_url=_base_url(source, "USER_SERVICE_BASE_URL", DEFAULT_USER_SERVICE_BASE_URL),
        user_service_connect_timeout_s=connect_timeout,
        user_service_timeout_s=total_timeout,
        upload_workers=_int_setting(source, "PHOTO_UPLOAD_WORKERS", DEFAULT_UPLOAD_WORKERS),
        sqlite_busy_timeout_ms=_int_setting(source, "SQLITE_BUSY_TIMEOUT_MS", DEFAULT_BUSY_TIMEOUT_MS, minimum=0),
        log_level=_log_level(source),
    )
