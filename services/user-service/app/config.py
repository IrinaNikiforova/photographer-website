"""Service configuration, read from environment variables.

Variable names follow docs/architecture/services/user-service.md, section 8. Where the owner decided
otherwise (fail-closed APP_ENV default, seed admin profile values), the decision is recorded in
README, Open issues.

The seed admin variables (SEED_ADMIN_PASSWORD, SEED_ADMIN_FIRST_NAME, SEED_ADMIN_LAST_NAME and
SEED_ADMIN_DATE_OF_BIRTH) are kept here as raw strings. They are read, defaulted and checked by app.seed,
and only when the seed admin account has to be created (design 6.1, steps 4 and 5).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

SEED_ADMIN_EMAIL = "admin@gmail.com"
DEV_SEED_ADMIN_PASSWORD = "admin!1"
DEVELOPMENT_ENV = "development"
# Anything other than "development" is treated as a non-development environment (fail closed):
# the seed password must then be configured explicitly (BR-19, AC-22).
DEFAULT_APP_ENV: Final = "production"
SEED_ADMIN_FIRST_NAME: Final = "Admin"
SEED_ADMIN_LAST_NAME: Final = "Admin"
SEED_ADMIN_DATE_OF_BIRTH: Final = "1980-01-01"
DEFAULT_LOG_LEVEL: Final = "INFO"
LOG_LEVELS: Final = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


class ConfigError(RuntimeError):
    """Raised when the configuration cannot start the service safely."""


@dataclass(frozen=True)
class Settings:
    app_env: str
    db_path: Path
    host: str
    port: int
    token_ttl_seconds: int
    argon2_memory_kib: int
    argon2_time_cost: int
    argon2_parallelism: int
    hash_workers: int
    sqlite_busy_timeout_ms: int
    # Raw seed values as set in the environment (None when the variable is absent). Not validated here.
    seed_admin_password: str | None = None
    log_level: str = DEFAULT_LOG_LEVEL
    seed_admin_first_name: str | None = None
    seed_admin_last_name: str | None = None
    seed_admin_date_of_birth: str | None = None


def _present(env: Mapping[str, str], name: str) -> str | None:
    """The stripped value, or None when the variable is unset or blank."""
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return None
    return raw.strip()


def _int_setting(env: Mapping[str, str], name: str, default: int, minimum: int = 1) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}")
    return value


def _log_level(env: Mapping[str, str]) -> str:
    value = _present(env, "LOG_LEVEL")
    if value is None:
        return DEFAULT_LOG_LEVEL
    level = value.upper()
    if level not in LOG_LEVELS:
        raise ConfigError("LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL")
    return level


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from the environment. Raises ConfigError on invalid non-seed configuration.

    The seed admin variables are returned as they are set. A flagged start never reads them (design 6.1, step 1).
    """
    source: Mapping[str, str] = os.environ if env is None else env
    app_env = _present(source, "APP_ENV") or DEFAULT_APP_ENV
    return Settings(
        app_env=app_env,
        db_path=Path(source.get("USER_SERVICE_DB_PATH", "./data/user-service.sqlite3")),
        host=source.get("HOST", "127.0.0.1"),
        port=_int_setting(source, "PORT", 8001, minimum=0),
        token_ttl_seconds=_int_setting(source, "AUTH_TOKEN_TTL_SECONDS", 28800),
        argon2_memory_kib=_int_setting(source, "ARGON2_MEMORY_KIB", 19456, minimum=8),
        argon2_time_cost=_int_setting(source, "ARGON2_TIME_COST", 2),
        argon2_parallelism=_int_setting(source, "ARGON2_PARALLELISM", 1),
        hash_workers=_int_setting(source, "HASH_WORKERS", 2),
        sqlite_busy_timeout_ms=_int_setting(source, "SQLITE_BUSY_TIMEOUT_MS", 5000, minimum=0),
        log_level=_log_level(source),
        seed_admin_password=source.get("SEED_ADMIN_PASSWORD"),
        seed_admin_first_name=source.get("SEED_ADMIN_FIRST_NAME"),
        seed_admin_last_name=source.get("SEED_ADMIN_LAST_NAME"),
        seed_admin_date_of_birth=source.get("SEED_ADMIN_DATE_OF_BIRTH"),
    )
