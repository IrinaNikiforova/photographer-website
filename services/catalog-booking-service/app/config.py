"""Service configuration, read from environment variables with local-development defaults.

Variable names follow docs/architecture/services/catalog-booking-service.md section 8 and overview section 8.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import time
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_DB_PATH: Final = "./data/catalog-booking-service.sqlite3"
DEFAULT_USER_SERVICE_BASE_URL: Final = "http://127.0.0.1:8001"
DEFAULT_CONNECT_TIMEOUT_S: Final = 1.0
DEFAULT_TOTAL_TIMEOUT_S: Final = 3.0
DEFAULT_SLOT_TIME_ZONE: Final = "America/Toronto"
DEFAULT_SLOT_OPENING_TIME: Final = "08:00"
DEFAULT_SLOT_LAST_START_TIME: Final = "15:00"
DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 8003
DEFAULT_LOG_LEVEL: Final = "INFO"
DEFAULT_BUSY_TIMEOUT_MS: Final = 5000
LOG_LEVELS: Final = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
_CLOCK_PATTERN: Final = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")


class ConfigError(RuntimeError):
    """Raised when the configuration cannot start the service safely."""


@dataclass(frozen=True)
class Settings:
    db_path: Path
    user_service_base_url: str
    user_service_connect_timeout_s: float
    user_service_timeout_s: float
    slot_time_zone: str
    slot_opening_time: time
    slot_last_start_time: time
    host: str
    port: int
    log_level: str
    sqlite_busy_timeout_ms: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        source = os.environ if env is None else env
        settings = cls(
            db_path=Path(_text(source, "CATALOG_BOOKING_DB_PATH", DEFAULT_DB_PATH)),
            user_service_base_url=_text(source, "USER_SERVICE_BASE_URL", DEFAULT_USER_SERVICE_BASE_URL),
            user_service_connect_timeout_s=_positive_float(
                source, "USER_SERVICE_CONNECT_TIMEOUT_S", DEFAULT_CONNECT_TIMEOUT_S
            ),
            user_service_timeout_s=_positive_float(source, "USER_SERVICE_TIMEOUT_S", DEFAULT_TOTAL_TIMEOUT_S),
            slot_time_zone=_text(source, "SLOT_TIME_ZONE", DEFAULT_SLOT_TIME_ZONE),
            slot_opening_time=_whole_hour(source, "SLOT_OPENING_TIME", DEFAULT_SLOT_OPENING_TIME),
            slot_last_start_time=_whole_hour(source, "SLOT_LAST_START_TIME", DEFAULT_SLOT_LAST_START_TIME),
            host=_text(source, "HOST", DEFAULT_HOST),
            port=_port(source),
            log_level=_text(source, "LOG_LEVEL", DEFAULT_LOG_LEVEL).upper(),
            sqlite_busy_timeout_ms=_positive_int(source, "SQLITE_BUSY_TIMEOUT_MS", DEFAULT_BUSY_TIMEOUT_MS),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        """Check the values that cannot be checked one variable at a time."""
        if self.log_level not in LOG_LEVELS:
            raise ConfigError(f"LOG_LEVEL must be one of {sorted(LOG_LEVELS)}")
        if self.slot_opening_time > self.slot_last_start_time:
            raise ConfigError("SLOT_OPENING_TIME must not be later than SLOT_LAST_START_TIME")
        try:
            ZoneInfo(self.slot_time_zone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ConfigError(f"SLOT_TIME_ZONE is not a known IANA time zone: {self.slot_time_zone}") from exc


def _text(env: Mapping[str, str], name: str, default: str) -> str:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip()


def _positive_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if value <= 0:
        raise ConfigError(f"{name} must be greater than 0")
    return value


def _positive_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if value < 1:
        raise ConfigError(f"{name} must be at least 1")
    return value


def _port(env: Mapping[str, str]) -> int:
    value = _positive_int(env, "PORT", DEFAULT_PORT)
    if value > 65535:
        raise ConfigError("PORT must be between 1 and 65535")
    return value


def _whole_hour(env: Mapping[str, str], name: str, default: str) -> time:
    """A slot grid time: HH:MM with minutes 00, because the slot step is one hour (design 6.3)."""
    text = _text(env, name, default)
    match = _CLOCK_PATTERN.fullmatch(text)
    if match is None or match.group(2) != "00":
        raise ConfigError(f"{name} must be a whole hour in HH:00 form")
    return time(hour=int(match.group(1)))
