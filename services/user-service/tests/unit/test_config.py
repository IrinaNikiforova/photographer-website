"""Unit tests for configuration: non-seed settings, the raw seed variables, LOG_LEVEL and refusal to start.

The seed variables are kept as raw strings by load_settings and are read, defaulted and checked only when the seed
admin account is created (design 6.1, steps 4 and 5; owner rule; ADR-0011 sixth amendment). Those checks are tested
in tests/unit/test_seed_flag.py, where they run through the real start-up path.
"""

from __future__ import annotations

import pytest

from app.config import ConfigError, load_settings
from app.main import main

ENV_VARIABLES = (
    "APP_ENV",
    "SEED_ADMIN_PASSWORD",
    "SEED_ADMIN_FIRST_NAME",
    "SEED_ADMIN_LAST_NAME",
    "SEED_ADMIN_DATE_OF_BIRTH",
    "LOG_LEVEL",
    "USER_SERVICE_DB_PATH",
)


@pytest.fixture
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove the variables this module reads from the real environment, so the developer's shell cannot leak in."""
    for name in ENV_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


# ----- seed admin variables: kept raw, never checked at load time (design 6.1, steps 1, 4 and 5) -----


@pytest.mark.ac("BR-19", "AC-22")
def test_unset_seed_password_is_none(clean_environment: pytest.MonkeyPatch) -> None:
    settings = load_settings({})
    assert settings.app_env == "production"
    assert settings.seed_admin_password is None


@pytest.mark.ac("BR-19")
def test_seed_password_is_kept_as_set_and_the_development_default_is_not_resolved_here() -> None:
    settings = load_settings({"APP_ENV": "development"})
    assert settings.app_env == "development"
    assert settings.seed_admin_password is None  # the development default is applied only when creating (app.seed)


@pytest.mark.ac("BR-19")
def test_configured_seed_password_is_kept_raw() -> None:
    assert load_settings({"APP_ENV": "production", "SEED_ADMIN_PASSWORD": "Adm1n!x"}).seed_admin_password == "Adm1n!x"
    assert (
        load_settings({"APP_ENV": "development", "SEED_ADMIN_PASSWORD": "Secret9!"}).seed_admin_password == "Secret9!"
    )


@pytest.mark.ac("AC-22", "BR-10", "BR-11", "BR-20")
def test_a_seed_password_that_fails_the_policy_does_not_stop_the_load() -> None:
    """A weak value is checked only when the seed account is created (BR-20; design 6.1, step 1)."""
    assert load_settings({"APP_ENV": "production", "SEED_ADMIN_PASSWORD": "admin"}).seed_admin_password == "admin"
    assert load_settings({"APP_ENV": "development", "SEED_ADMIN_PASSWORD": "admin"}).seed_admin_password == "admin"


@pytest.mark.ac("BR-1", "BR-44", "BR-20")
def test_seed_profile_values_are_kept_raw_and_not_checked_at_load_time() -> None:
    settings = load_settings(
        {
            "APP_ENV": "production",
            "SEED_ADMIN_FIRST_NAME": " Root ",
            "SEED_ADMIN_LAST_NAME": "Bad\x01Name",
            "SEED_ADMIN_DATE_OF_BIRTH": "2020-01-01",
        }
    )
    assert settings.seed_admin_first_name == " Root "
    assert settings.seed_admin_last_name == "Bad\x01Name"
    assert settings.seed_admin_date_of_birth == "2020-01-01"


@pytest.mark.ac("BR-1")
def test_unset_seed_profile_values_are_none() -> None:
    settings = load_settings({"APP_ENV": "development"})
    assert settings.seed_admin_first_name is None
    assert settings.seed_admin_last_name is None
    assert settings.seed_admin_date_of_birth is None


# ----- defaults and other settings -----


@pytest.mark.ac("BR-19", "BR-1")
def test_defaults_in_development() -> None:
    settings = load_settings({"APP_ENV": "development"})
    assert settings.token_ttl_seconds == 28800
    assert settings.argon2_memory_kib == 19456
    assert settings.argon2_time_cost == 2
    assert settings.argon2_parallelism == 1
    assert settings.hash_workers == 2
    assert settings.sqlite_busy_timeout_ms == 5000
    assert settings.port == 8001
    assert settings.log_level == "INFO"
    assert str(settings.db_path) == "data/user-service.sqlite3"


def test_integer_settings_must_be_integers_and_in_range() -> None:
    with pytest.raises(ConfigError):
        load_settings({"APP_ENV": "development", "PORT": "eighty"})
    with pytest.raises(ConfigError):
        load_settings({"APP_ENV": "development", "HASH_WORKERS": "0"})


def test_overrides_are_read_from_the_environment_mapping() -> None:
    settings = load_settings(
        {
            "APP_ENV": "development",
            "USER_SERVICE_DB_PATH": "/var/lib/us/db.sqlite3",
            "PORT": "9100",
            "AUTH_TOKEN_TTL_SECONDS": "600",
            "ARGON2_MEMORY_KIB": "65536",
            "SQLITE_BUSY_TIMEOUT_MS": "2500",
        }
    )
    assert str(settings.db_path) == "/var/lib/us/db.sqlite3"
    assert settings.port == 9100
    assert settings.token_ttl_seconds == 600
    assert settings.argon2_memory_kib == 65536
    assert settings.sqlite_busy_timeout_ms == 2500


# ----- LOG_LEVEL -----


@pytest.mark.ac("overview 3.5")
@pytest.mark.parametrize("value", ["debug", "INFO", "Warning", "error", "CRITICAL"])
def test_valid_log_levels_are_accepted_and_normalised(value: str) -> None:
    assert load_settings({"APP_ENV": "development", "LOG_LEVEL": value}).log_level == value.upper()


@pytest.mark.ac("overview 3.5")
@pytest.mark.parametrize("value", ["verbose", "WARN", "NOTSET", "10"])
def test_invalid_log_level_is_a_config_error(value: str) -> None:
    with pytest.raises(ConfigError, match="LOG_LEVEL"):
        load_settings({"APP_ENV": "development", "LOG_LEVEL": value})


@pytest.mark.ac("overview 3.5")
def test_main_exits_with_code_2_for_an_invalid_log_level(clean_environment: pytest.MonkeyPatch) -> None:
    clean_environment.setenv("APP_ENV", "development")
    clean_environment.setenv("LOG_LEVEL", "verbose")
    assert main() == 2
