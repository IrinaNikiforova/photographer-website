"""Seeded admin account across restarts and the seed password rule (REQ-001 AC-20 to AC-23; BR-19, BR-20).

Design section 6.1 defines the seed password rule.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import ConfigError, Settings, load_settings
from app.factory import create_application
from app.main import main
from tests.api.conftest import Member
from tests.conftest import FakeClock
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    ApiClient,
    count_accounts,
    login,
    read_user_row,
    running_server,
)

NO_PASSWORD_ENV = ("APP_ENV", "SEED_ADMIN_PASSWORD", "SEED_ADMIN_FIRST_NAME", "LOG_LEVEL")


def _with(settings: Settings, **changes: object) -> Settings:
    return Settings(**{**settings.__dict__, **changes})


@pytest.mark.ac("AC-20", "BR-19")
def test_first_start_creates_exactly_one_seed_admin(settings: Settings, clock: FakeClock) -> None:
    application = create_application(settings, clock)
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert count_accounts(settings.db_path, SEED_ADMIN_EMAIL) == 1
        row = read_user_row(settings.db_path, SEED_ADMIN_EMAIL)
        assert (row["role"], row["account_status"], row["failed_login_attempts"]) == ("ADMIN", "ACTIVE", 0)
        assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200


@pytest.mark.ac("AC-21", "BR-20")
def test_restart_does_not_create_a_second_admin_or_reset_the_password(settings: Settings, clock: FakeClock) -> None:
    create_application(settings, clock)
    # Restart with a different configured seed value. The existing account must not change.
    application = create_application(_with(settings, seed_admin_password="Other9!!"), clock)
    assert count_accounts(settings.db_path, SEED_ADMIN_EMAIL) == 1
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200
        assert login(api, SEED_ADMIN_EMAIL, "Other9!!").status == 401


@pytest.mark.ac("AC-21", "BR-20")
def test_restart_keeps_an_existing_admin_password_changed_at_runtime(settings: Settings, clock: FakeClock) -> None:
    application = create_application(settings, clock)
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        token = login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).json["accessToken"]
        admin_id = api.get("/api/v1/users/me", token=token).json["id"]
        assert (
            api.put(f"/api/v1/users/{admin_id}/password", body={"newPassword": "Runtime9!"}, token=token).status == 200
        )
    application = create_application(settings, clock)
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, SEED_ADMIN_EMAIL, "Runtime9!").status == 200
        assert count_accounts(settings.db_path, SEED_ADMIN_EMAIL) == 1


# ----- seed password: account exists / creation with development / creation without password -----


@pytest.mark.ac("BR-19", "AC-21")
def test_existing_seed_account_starts_without_any_seed_password(settings: Settings, clock: FakeClock) -> None:
    create_application(settings, clock)  # creates the account with the test password
    production_without_password = _with(settings, app_env="production", seed_admin_password=None)
    application = create_application(production_without_password, clock)  # must not raise
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200


@pytest.mark.ac("BR-19")
def test_creating_the_seed_account_in_development_uses_the_development_default(
    tmp_path: Path, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in NO_PASSWORD_ENV:
        monkeypatch.delenv(name, raising=False)
    settings = load_settings({"APP_ENV": "development", "USER_SERVICE_DB_PATH": str(tmp_path / "dev.sqlite3")})
    application = create_application(settings, clock)
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, SEED_ADMIN_EMAIL, "admin!1").status == 200


@pytest.mark.ac("BR-19", "AC-22")
def test_creating_the_seed_account_without_development_and_without_a_password_refuses_to_start(
    tmp_path: Path, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in NO_PASSWORD_ENV:
        monkeypatch.delenv(name, raising=False)
    db_path = tmp_path / "fresh.sqlite3"
    settings = load_settings({"APP_ENV": "production", "USER_SERVICE_DB_PATH": str(db_path)})
    with pytest.raises(ConfigError, match="SEED_ADMIN_PASSWORD is required"):
        create_application(settings, clock)
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0


@pytest.mark.ac("BR-19", "AC-22")
def test_main_exits_with_code_2_when_the_seed_account_must_be_created_without_a_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in NO_PASSWORD_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("USER_SERVICE_DB_PATH", str(tmp_path / "unset.sqlite3"))
    assert main() == 2


@pytest.mark.ac("BR-19", "AC-22")
def test_unset_app_env_with_an_existing_account_starts_without_a_password(
    tmp_path: Path, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "existing.sqlite3"
    create_application(_with(load_settings({"APP_ENV": "development", "USER_SERVICE_DB_PATH": str(db_path)})), clock)
    for name in NO_PASSWORD_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("USER_SERVICE_DB_PATH", str(db_path))
    settings = load_settings()
    assert settings.seed_admin_password is None
    create_application(settings, clock)  # must not raise: the account already exists


# ----- seed profile (BR-1, BR-44; owner decision) -----


@pytest.mark.ac("BR-1", "BR-19")
def test_seeded_admin_has_the_default_profile(api: ApiClient) -> None:
    token = login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).json["accessToken"]
    me = api.get("/api/v1/users/me", token=token)
    assert me.status == 200
    assert (me.json["firstName"], me.json["lastName"], me.json["dateOfBirth"]) == ("Admin", "Admin", "1980-01-01")
    assert (me.json["role"], me.json["accountStatus"]) == ("ADMIN", "ACTIVE")


@pytest.mark.ac("BR-1", "BR-19")
def test_seed_profile_comes_from_configuration_on_first_start(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    configured = _with(
        settings,
        db_path=tmp_path / "configured.sqlite3",
        seed_admin_first_name="Root",
        seed_admin_last_name="Operator",
        seed_admin_date_of_birth="1975-06-30",
    )
    create_application(configured, clock)
    row = read_user_row(configured.db_path, SEED_ADMIN_EMAIL)
    assert (row["first_name"], row["last_name"], row["date_of_birth"]) == ("Root", "Operator", "1975-06-30")


@pytest.mark.ac("BR-53", "ADR-0011", "BR-8")
def test_the_seed_flag_is_not_in_any_response_and_no_request_can_set_it(
    api: ApiClient, admin_token: str, member: Member, db_path: Path
) -> None:
    """The flag is internal (ADR-0011 decision 8): no response shows it, and no request body can set it."""
    me = api.get("/api/v1/users/me", token=admin_token)
    assert me.status == 200
    assert "is_seed_admin" not in me.raw.decode("utf-8")
    assert "isSeedAdmin" not in me.raw.decode("utf-8")
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"isSeedAdmin": True, "is_seed_admin": 1, "firstName": "Bea"},
        token=admin_token,
    )
    assert response.status == 200
    assert "isSeedAdmin" not in response.raw.decode("utf-8")
    assert read_user_row(db_path, member.email)["is_seed_admin"] == 0
    assert read_user_row(db_path, SEED_ADMIN_EMAIL)["is_seed_admin"] == 1
