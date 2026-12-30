"""The seed admin flag: migration 0003, its back-fill, the start-up check and the refusal (REQ-001 BR-53, AC-20, AC-21;
ADR-0011 decision 8 and its amendments; design sections 3.1, 3.2 and 6.1; owner decisions OI-25, OI-26 (c), OI-29).

Real SQLite files, no HTTP, except the last test, which checks the flag through the API.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import pytest

import app.seed as seed_module
from app.config import ConfigError, Settings, load_settings
from app.db import POST_MIGRATION_STEPS, Database, apply_migrations, default_migrations_dir
from app.factory import create_application
from app.main import main
from app.seed import SEED_EMAIL_HELD_MESSAGE
from tests.conftest import FakeClock
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    ApiClient,
    count_accounts,
    login,
    read_user_row,
    running_server,
)

SEED_ID = "5e000000-0000-4000-8000-000000000001"
HOLDER_ID = "5e000000-0000-4000-8000-000000000002"
OTHER_ID = "5e000000-0000-4000-8000-000000000003"
NO_PASSWORD_ENV = ("APP_ENV", "SEED_ADMIN_PASSWORD", "SEED_ADMIN_FIRST_NAME", "LOG_LEVEL")
# Every variable that main() and load_settings() read, cleared before a test sets its own values.
ENVIRONMENT = (
    "APP_ENV",
    "SEED_ADMIN_PASSWORD",
    "SEED_ADMIN_FIRST_NAME",
    "SEED_ADMIN_LAST_NAME",
    "SEED_ADMIN_DATE_OF_BIRTH",
    "LOG_LEVEL",
    "USER_SERVICE_DB_PATH",
)
WEAK_PASSWORD = "admin"  # fails the password policy (BR-10, BR-11)
BAD_NAME = "Bad\x01Name"  # a control character (BR-1)
TOO_LONG_NAME = "A" * 101  # more than 100 characters (BR-1)
UNDER_AGE_BIRTH_DATE = "2020-01-01"  # under 18 on the fake clock date (BR-44)


def _with(settings: Settings, **changes: object) -> Settings:
    return Settings(**{**settings.__dict__, **changes})


def _without_seed_password(settings: Settings) -> Settings:
    """A later start in production with no seed password: it must start whenever the seed account exists."""
    return _with(settings, app_env="production", seed_admin_password=None)


def _env(db_path: Path, **extra: str) -> dict[str, str]:
    """The environment mapping for load_settings: a production start on db_path, plus the given variables."""
    return {"APP_ENV": "production", "USER_SERVICE_DB_PATH": str(db_path), **extra}


def _clear_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)


def _create_version_2_database(path: Path, scratch: Path) -> None:
    """A database as it was written before migration 0003: schema versions 1 and 2 only."""
    old_migrations = scratch / "migrations-to-version-2"
    old_migrations.mkdir()
    for name in ("0001_initial_schema.sql", "0002_drop_address.sql"):
        text = (default_migrations_dir() / name).read_text(encoding="utf-8")
        (old_migrations / name).write_text(text, encoding="utf-8")
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        apply_migrations(conn, old_migrations)
    finally:
        conn.close()


def _insert_user_row(path: Path, email: str, *, user_id: str, role: str = "USER") -> None:
    """An account written with the columns that exist in every schema version from 2 on."""
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, role, "
            "account_status, failed_login_attempts, created_at, updated_at) "
            "VALUES (?, ?, 'stored-hash', 'Stored', 'Example', '1990-05-17', ?, 'ACTIVE', 0, "
            "'2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (user_id, email, role),
        )
    finally:
        conn.close()


def _rows(path: Path) -> list[dict[str, Any]]:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM users ORDER BY id").fetchall()]
    finally:
        conn.close()


def _columns(path: Path) -> set[str]:
    conn = sqlite3.connect(path)
    try:
        return {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    finally:
        conn.close()


def _user_version(path: Path) -> int:
    conn = sqlite3.connect(path)
    try:
        return int(conn.execute("PRAGMA user_version").fetchone()[0])
    finally:
        conn.close()


def _flagged_emails(path: Path) -> list[str]:
    conn = sqlite3.connect(path)
    try:
        return [row[0] for row in conn.execute("SELECT email FROM users WHERE is_seed_admin = 1 ORDER BY id")]
    finally:
        conn.close()


def _flag_of(path: Path, user_id: str) -> int:
    conn = sqlite3.connect(path)
    try:
        return int(conn.execute("SELECT is_seed_admin FROM users WHERE id = ?", (user_id,)).fetchone()[0])
    finally:
        conn.close()


def _execute(path: Path, sql: str, params: tuple[object, ...] = ()) -> None:
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.execute(sql, params)
    finally:
        conn.close()


def _without_flag_columns(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if key != "is_seed_admin"}


# ----- migration 0003 on a fresh database -----


@pytest.mark.ac("ADR-0011", "OI-25")
def test_migration_0003_adds_the_flag_column_and_the_partial_unique_index(tmp_path: Path) -> None:
    path = tmp_path / "fresh.sqlite3"
    Database(path, busy_timeout_ms=5000).initialise()
    assert _user_version(path) == 3
    assert "is_seed_admin" in _columns(path)
    conn = sqlite3.connect(path)
    try:
        index_sql = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = 'ux_users_seed_admin'")
        sql = index_sql.fetchone()[0]
    finally:
        conn.close()
    assert "UNIQUE" in sql
    assert "WHERE is_seed_admin = 1" in sql


@pytest.mark.ac("ADR-0011", "OI-25")
def test_the_flag_accepts_only_zero_or_one_and_at_most_one_row_may_carry_it(tmp_path: Path) -> None:
    path = tmp_path / "constraints.sqlite3"
    Database(path, busy_timeout_ms=5000).initialise()
    _insert_user_row(path, "one@example.com", user_id=HOLDER_ID)
    _insert_user_row(path, "two@example.com", user_id=OTHER_ID)
    with pytest.raises(sqlite3.IntegrityError):
        _execute(path, "UPDATE users SET is_seed_admin = 2 WHERE id = ?", (HOLDER_ID,))
    _execute(path, "UPDATE users SET is_seed_admin = 1 WHERE id = ?", (HOLDER_ID,))
    with pytest.raises(sqlite3.IntegrityError):
        _execute(path, "UPDATE users SET is_seed_admin = 1 WHERE id = ?", (OTHER_ID,))


# ----- migration 0003 on a database written before it -----


@pytest.mark.ac("ADR-0011", "OI-26", "BR-53")
def test_migration_0003_on_a_database_with_a_seed_row_flags_that_row_and_changes_nothing_else(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, "Admin@Gmail.com", user_id=SEED_ID, role="ADMIN")
    _insert_user_row(settings.db_path, VALID_EMAIL, user_id=OTHER_ID)
    before = {row["id"]: row for row in _rows(settings.db_path)}

    create_application(_without_seed_password(settings), clock)  # applies 0003; no seed setting is read

    assert _user_version(settings.db_path) == 3
    after = {row["id"]: row for row in _rows(settings.db_path)}
    assert _flag_of(settings.db_path, SEED_ID) == 1
    assert _flag_of(settings.db_path, OTHER_ID) == 0
    for user_id, row in before.items():
        assert _without_flag_columns(after[user_id]) == _without_flag_columns(row)


@pytest.mark.ac("ADR-0011", "OI-26", "BR-53")
def test_migration_0003_on_a_database_without_a_seed_row_flags_nothing_until_the_seed_is_created(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, VALID_EMAIL, user_id=OTHER_ID)
    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    assert _flagged_emails(settings.db_path) == []

    create_application(settings, clock)  # no seed account: the seed step creates the flagged one

    assert _flagged_emails(settings.db_path) == [SEED_ADMIN_EMAIL]
    assert count_accounts(settings.db_path) == 2


@pytest.mark.ac("ADR-0011", "OI-26", "BR-53")
def test_migration_0003_back_fill_flags_an_unflagged_admin_holder_of_the_seed_email_in_the_migration_start(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    """Design 6.1, step 2 and owner rule 3: the start that applies 0003 flags an ADMIN holder of the seed e-mail."""
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")

    create_application(_without_seed_password(settings), clock)  # must not refuse: the holder is flagged

    assert _flagged_emails(settings.db_path) == [SEED_ADMIN_EMAIL]
    assert _flag_of(settings.db_path, HOLDER_ID) == 1


@pytest.mark.ac("ADR-0011", "OI-26", "BR-19")
def test_a_failed_back_fill_rolls_back_the_migration_and_the_next_start_applies_both(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")
    real_back_fill = POST_MIGRATION_STEPS[3]
    attempts: list[int] = []

    def fail_once(conn: sqlite3.Connection) -> object:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("simulated back-fill failure")
        return real_back_fill(conn)

    monkeypatch.setitem(POST_MIGRATION_STEPS, 3, fail_once)
    with pytest.raises(RuntimeError, match="simulated back-fill failure"):
        Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    assert _user_version(settings.db_path) == 2
    assert "is_seed_admin" not in _columns(settings.db_path)

    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()

    assert _user_version(settings.db_path) == 3
    assert _flag_of(settings.db_path, HOLDER_ID) == 1
    assert len(attempts) == 2


# ----- later starts: no back-fill, no second flagged account, refusal -----


@pytest.mark.ac("ADR-0011", "OI-29", "OI-26")
def test_a_later_start_never_back_fills_and_refuses_when_the_seed_email_has_no_flagged_holder(
    settings: Settings, clock: FakeClock
) -> None:
    create_application(settings, clock)  # the flagged seed account
    _execute(
        settings.db_path,
        "UPDATE users SET is_seed_admin = 0, email = ? WHERE is_seed_admin = 1",
        ("moved@example.com",),
    )
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)

    with pytest.raises(ConfigError) as refused:
        create_application(_without_seed_password(settings), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _flag_of(settings.db_path, HOLDER_ID) == 0
    assert _flagged_emails(settings.db_path) == []


@pytest.mark.ac("OI-29", "BR-19")
def test_main_exits_with_code_2_and_the_refusal_names_the_setting_but_not_its_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db_path = tmp_path / "held.sqlite3"
    Database(db_path, busy_timeout_ms=5000).initialise()
    _insert_user_row(db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)
    for name in NO_PASSWORD_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("APP_ENV", "development")  # the seed password default is then the one that must stay hidden
    monkeypatch.setenv("USER_SERVICE_DB_PATH", str(db_path))

    with caplog.at_level(logging.ERROR):
        assert main() == 2

    assert SEED_EMAIL_HELD_MESSAGE in caplog.text
    assert "SEED_ADMIN_PASSWORD" in caplog.text
    assert "not a flagged ADMIN account" in caplog.text
    assert SEED_ADMIN_EMAIL not in caplog.text
    assert TEST_SEED_PASSWORD not in caplog.text
    assert _flag_of(db_path, HOLDER_ID) == 0


# ----- later starts with a flagged account -----


@pytest.mark.ac("BR-53", "AC-21")
def test_restarts_never_create_a_second_flagged_account(settings: Settings, clock: FakeClock) -> None:
    create_application(settings, clock)
    create_application(_without_seed_password(settings), clock)
    create_application(_without_seed_password(settings), clock)
    assert _flagged_emails(settings.db_path) == [SEED_ADMIN_EMAIL]
    assert count_accounts(settings.db_path) == 1


@pytest.mark.ac("BR-53", "BR-20")
def test_a_renamed_seed_admin_is_still_recognised_by_its_flag(settings: Settings, clock: FakeClock) -> None:
    """An ADMIN may change the seed account's e-mail (BR-29). The flag keeps the identity, so no second seed appears."""
    create_application(settings, clock)
    _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))

    create_application(_without_seed_password(settings), clock)

    assert count_accounts(settings.db_path) == 1
    assert _flagged_emails(settings.db_path) == ["renamed@example.com"]


@pytest.mark.ac("BR-53", "BR-20", "ADR-0011")
def test_a_deleted_seed_account_is_recreated_with_the_flag_and_a_later_start_adds_no_second_flag(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (d), design 6.1 step 6 and OQ-100: a row removed outside the API is created again with the flag."""
    create_application(settings, clock)
    _execute(settings.db_path, "DELETE FROM users WHERE is_seed_admin = 1")
    assert count_accounts(settings.db_path) == 0

    create_application(settings, clock)
    assert _flagged_emails(settings.db_path) == [SEED_ADMIN_EMAIL]

    create_application(_without_seed_password(settings), clock)
    assert count_accounts(settings.db_path) == 1
    assert _flagged_emails(settings.db_path) == [SEED_ADMIN_EMAIL]


# ----- ADR-0011 sixth amendment (owner rules 1 to 5, 2026-12-01): refusal scope, creation guard, OI-35 -----


@pytest.mark.ac("AC-121", "BR-53", "OI-29")
def test_a_user_holder_of_the_seed_email_refuses_the_start_when_no_admin_exists(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (i), rule 1: a USER holder and no ADMIN account refuse the start before any seed setting is read."""
    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)  # role USER
    before = _rows(settings.db_path)

    # Production with no seed password: a read of the password would raise a different ConfigError.
    with pytest.raises(ConfigError) as refused:
        create_application(_without_seed_password(settings), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _rows(settings.db_path) == before
    assert _flagged_emails(settings.db_path) == []


@pytest.mark.ac("AC-121", "BR-53", "OI-34")
def test_a_user_holder_of_the_seed_email_refuses_the_start_even_when_a_flagged_account_exists(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (j), rule 1: a flagged account does not excuse a USER holder of the seed e-mail."""
    create_application(settings, clock)  # the flagged seed account
    _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)  # role USER
    before = _rows(settings.db_path)

    with pytest.raises(ConfigError) as refused:
        create_application(_without_seed_password(settings), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _rows(settings.db_path) == before


@pytest.mark.ac("AC-121", "BR-53", "ADR-0011")
def test_the_migration_0003_start_flags_no_user_holder_and_refuses_the_start(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    """Plan 2.7 (k), rule 3: the back-fill never flags a USER holder; the start is refused, the migration commits."""
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, VALID_EMAIL, user_id=OTHER_ID, role="ADMIN")
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)  # role USER
    before = {row["id"]: _without_flag_columns(row) for row in _rows(settings.db_path)}

    with pytest.raises(ConfigError) as refused:
        create_application(_without_seed_password(settings), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _user_version(settings.db_path) == 3
    assert _flagged_emails(settings.db_path) == []
    after = {row["id"]: _without_flag_columns(row) for row in _rows(settings.db_path)}
    assert after == before


@pytest.mark.ac("OI-29", "AC-121", "ADR-0011")
def test_an_unflagged_admin_holder_refuses_the_start_when_no_flagged_account_exists(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (l), rule 2 (OI-29): an unflagged ADMIN holder and no flagged account refuse the start."""
    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")
    before = _rows(settings.db_path)

    with pytest.raises(ConfigError) as refused:
        create_application(_without_seed_password(settings), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _rows(settings.db_path) == before
    assert _flagged_emails(settings.db_path) == []


@pytest.mark.ac("OI-29", "AC-121", "ADR-0011")
def test_an_unflagged_holder_that_appears_after_the_check_refuses_the_insert_under_the_lock(
    settings: Settings, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Plan 2.7 (e), design 6.1 step 6: the start checks the seed e-mail, then a holder appears before the write.

    The seed inputs are read after the start-up check and before the write transaction, so the holder is inserted
    in that window. The insert is repeated under the write lock, which then refuses the start (rule 2): nothing is
    inserted and the holder is neither changed nor flagged.
    """
    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    real_seed_inputs = seed_module.seed_inputs

    def holder_appears_first(*args: Any, **kwargs: Any) -> Any:
        _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")
        return real_seed_inputs(*args, **kwargs)

    monkeypatch.setattr(seed_module, "seed_inputs", holder_appears_first)

    with pytest.raises(ConfigError) as refused:
        create_application(_with(settings, seed_admin_password=TEST_SEED_PASSWORD), clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert [row["id"] for row in _rows(settings.db_path)] == [HOLDER_ID]
    assert _flag_of(settings.db_path, HOLDER_ID) == 0


@pytest.mark.ac("ADR-0011", "OI-26", "BR-19")
def test_migration_0003_back_fill_matches_the_seed_email_in_upper_case_and_leaves_other_admins(
    settings: Settings, clock: FakeClock, tmp_path: Path
) -> None:
    """Plan 2.7 (h), design 6.1 step 2: the seed e-mail in upper case is flagged; another ADMIN changes nothing."""
    _create_version_2_database(settings.db_path, tmp_path)
    _insert_user_row(settings.db_path, "ADMIN@GMAIL.COM", user_id=HOLDER_ID, role="ADMIN")
    _insert_user_row(settings.db_path, "other.admin@example.com", user_id=OTHER_ID, role="ADMIN")
    before = {row["id"]: _without_flag_columns(row) for row in _rows(settings.db_path)}

    create_application(_without_seed_password(settings), clock)

    after = {row["id"]: row for row in _rows(settings.db_path)}
    assert _flag_of(settings.db_path, HOLDER_ID) == 1
    assert _flag_of(settings.db_path, OTHER_ID) == 0
    assert {user_id: _without_flag_columns(row) for user_id, row in after.items()} == before


@pytest.mark.ac("AC-122", "BR-53", "ADR-0011")
def test_an_unflagged_admin_holder_is_left_unchanged_when_a_flagged_account_exists(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 test (m), revision 13 (OI-35, owner answer 2026-12-01, option 2; AC-122).

    The start continues with the flagged account as the seed admin. The seed values come through load_settings with
    invalid values, and none is read, so the start does not stop. No seed account is created, the unflagged ADMIN
    holder keeps its row, and the flagged account logs in with its stored password.
    """
    create_application(settings, clock)  # the flagged seed account, with TEST_SEED_PASSWORD
    _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")
    before = _rows(settings.db_path)
    start = load_settings(
        _env(
            settings.db_path,
            SEED_ADMIN_PASSWORD=WEAK_PASSWORD,
            SEED_ADMIN_FIRST_NAME=BAD_NAME,
            SEED_ADMIN_DATE_OF_BIRTH=UNDER_AGE_BIRTH_DATE,
        )
    )

    application = create_application(start, clock)  # must not raise

    assert _rows(settings.db_path) == before
    assert _flagged_emails(settings.db_path) == ["renamed@example.com"]
    assert _flag_of(settings.db_path, HOLDER_ID) == 0
    assert count_accounts(settings.db_path) == 2
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, "renamed@example.com", TEST_SEED_PASSWORD).status == 200


@pytest.mark.ac("BR-53", "BR-19", "ADR-0011")
def test_a_start_with_a_seed_password_creates_no_second_flagged_row_after_the_seed_admin_was_renamed(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (o), rule 5: nobody holds the seed e-mail and a flagged account exists, so the creation guard stops
    the seed step even though a seed password is configured."""
    create_application(settings, clock)
    _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))

    create_application(settings, clock)
    create_application(settings, clock)

    assert count_accounts(settings.db_path) == 1
    assert _flagged_emails(settings.db_path) == ["renamed@example.com"]


# ----- seed values are read only when the seed account is created (design 6.1, steps 1, 3, 4 and 5) -----


class _StubServer:
    """Stands in for Waitress so that main() can return 0 without serving requests."""

    def run(self) -> None:
        return None

    def close(self) -> None:
        return None


@pytest.mark.ac("BR-19", "BR-20", "AC-21")
def test_main_exits_0_on_a_flagged_start_with_invalid_seed_values(
    settings: Settings, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 1 (a): an existing flagged account. A weak password and invalid names do not stop the start (exit 0)."""
    create_application(settings, clock)
    before = _rows(settings.db_path)
    _clear_environment(monkeypatch)
    monkeypatch.setenv("USER_SERVICE_DB_PATH", str(settings.db_path))
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", WEAK_PASSWORD)
    monkeypatch.setenv("SEED_ADMIN_FIRST_NAME", BAD_NAME)
    monkeypatch.setenv("SEED_ADMIN_LAST_NAME", TOO_LONG_NAME)
    monkeypatch.setenv("SEED_ADMIN_DATE_OF_BIRTH", UNDER_AGE_BIRTH_DATE)
    monkeypatch.setattr("app.main.create_http_server", lambda application, host, port: _StubServer())

    assert main() == 0

    assert _rows(settings.db_path) == before


@pytest.mark.ac("BR-19", "BR-20", "AC-21")
def test_a_flagged_start_with_a_weak_password_and_bad_names_changes_no_row(
    settings: Settings, clock: FakeClock
) -> None:
    """Item 1 (a) through load_settings, the path a real start takes, and with the seed e-mail renamed."""
    create_application(settings, clock)
    _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))
    before = _rows(settings.db_path)
    start = load_settings(
        _env(
            settings.db_path,
            SEED_ADMIN_PASSWORD=WEAK_PASSWORD,
            SEED_ADMIN_FIRST_NAME=BAD_NAME,
            SEED_ADMIN_LAST_NAME=TOO_LONG_NAME,
            SEED_ADMIN_DATE_OF_BIRTH=UNDER_AGE_BIRTH_DATE,
        )
    )

    create_application(start, clock)  # must not raise

    assert _rows(settings.db_path) == before
    assert _flagged_emails(settings.db_path) == ["renamed@example.com"]


@pytest.mark.ac("AC-121", "BR-53", "OI-29")
@pytest.mark.parametrize("flagged", [False, True])
def test_a_non_admin_holder_is_refused_with_the_rule_1_message_not_the_policy_message(
    settings: Settings, clock: FakeClock, flagged: bool
) -> None:
    """Item 1 (b): a non-ADMIN holder of the seed e-mail. A weak password and a bad name do not change the message:
    the rule 1 refusal comes first, and the seed values are not read."""
    if flagged:
        create_application(settings, clock)  # the flagged seed account
        _execute(settings.db_path, "UPDATE users SET email = ? WHERE is_seed_admin = 1", ("renamed@example.com",))
    else:
        Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID)  # role USER
    before = _rows(settings.db_path)
    start = load_settings(_env(settings.db_path, SEED_ADMIN_PASSWORD=WEAK_PASSWORD, SEED_ADMIN_FIRST_NAME=BAD_NAME))

    with pytest.raises(ConfigError) as refused:
        create_application(start, clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert "password policy" not in str(refused.value)
    assert "SEED_ADMIN_FIRST_NAME" not in str(refused.value)
    assert _rows(settings.db_path) == before


@pytest.mark.ac("OI-29", "AC-121", "ADR-0011")
def test_an_unflagged_admin_holder_is_refused_with_the_rule_2_message_not_the_policy_message(
    settings: Settings, clock: FakeClock
) -> None:
    """Item 1 (b), rule 2: an unflagged ADMIN holder and no flagged account. Weak values do not change the message."""
    Database(settings.db_path, settings.sqlite_busy_timeout_ms).initialise()
    _insert_user_row(settings.db_path, SEED_ADMIN_EMAIL, user_id=HOLDER_ID, role="ADMIN")
    before = _rows(settings.db_path)
    start = load_settings(_env(settings.db_path, SEED_ADMIN_PASSWORD=WEAK_PASSWORD, SEED_ADMIN_LAST_NAME=TOO_LONG_NAME))

    with pytest.raises(ConfigError) as refused:
        create_application(start, clock)

    assert str(refused.value) == SEED_EMAIL_HELD_MESSAGE
    assert _rows(settings.db_path) == before


@pytest.mark.ac("BR-19", "AC-22", "BR-10", "BR-11")
def test_creating_the_seed_account_with_a_weak_password_refuses_and_writes_nothing(
    settings: Settings, clock: FakeClock
) -> None:
    start = load_settings(_env(settings.db_path, SEED_ADMIN_PASSWORD=WEAK_PASSWORD))

    with pytest.raises(ConfigError, match="password policy"):
        create_application(start, clock)

    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-19", "AC-22", "BR-10", "BR-11")
def test_a_configured_weak_seed_password_is_refused_on_creation_even_in_development(
    settings: Settings, clock: FakeClock
) -> None:
    """A configured value wins over the development default, so a weak configured value is refused."""
    start = load_settings(_env(settings.db_path, APP_ENV="development", SEED_ADMIN_PASSWORD=WEAK_PASSWORD))

    with pytest.raises(ConfigError, match="password policy"):
        create_application(start, clock)

    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-19", "AC-22")
@pytest.mark.parametrize("app_env", ["Development", "DEVELOPMENT", "staging", "production", " "])
def test_the_development_default_applies_only_to_the_exact_value_development(
    settings: Settings, clock: FakeClock, app_env: str
) -> None:
    start = load_settings(_env(settings.db_path, APP_ENV=app_env))

    with pytest.raises(ConfigError, match="SEED_ADMIN_PASSWORD is required"):
        create_application(start, clock)

    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-19", "AC-22")
def test_a_blank_seed_password_counts_as_unset_when_creating(settings: Settings, clock: FakeClock) -> None:
    start = load_settings(_env(settings.db_path, APP_ENV="staging", SEED_ADMIN_PASSWORD=""))

    with pytest.raises(ConfigError, match="SEED_ADMIN_PASSWORD is required"):
        create_application(start, clock)

    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-10", "BR-11", "BR-19")
@pytest.mark.parametrize("spaces", [" ", "   "])
def test_a_seed_password_of_spaces_is_a_value_and_fails_the_policy_in_development(
    settings: Settings, clock: FakeClock, spaces: str
) -> None:
    start = load_settings(_env(settings.db_path, APP_ENV="development", SEED_ADMIN_PASSWORD=spaces))

    with pytest.raises(ConfigError, match="does not meet the password policy"):
        create_application(start, clock)

    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-1", "BR-19")
@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("SEED_ADMIN_FIRST_NAME", BAD_NAME),
        ("SEED_ADMIN_FIRST_NAME", TOO_LONG_NAME),
        ("SEED_ADMIN_LAST_NAME", BAD_NAME),
        ("SEED_ADMIN_LAST_NAME", TOO_LONG_NAME),
    ],
)
def test_creating_the_seed_account_with_an_invalid_name_names_the_variable_and_writes_nothing(
    settings: Settings, clock: FakeClock, variable: str, value: str
) -> None:
    start = load_settings(_env(settings.db_path, SEED_ADMIN_PASSWORD=TEST_SEED_PASSWORD, **{variable: value}))

    with pytest.raises(ConfigError) as refused:
        create_application(start, clock)

    assert variable in str(refused.value)
    assert value not in str(refused.value)
    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-1", "BR-44", "BR-19")
@pytest.mark.parametrize("value", ["1980/01/01", "1990-02-30", UNDER_AGE_BIRTH_DATE])
def test_creating_the_seed_account_with_an_invalid_date_of_birth_names_the_variable(
    settings: Settings, clock: FakeClock, value: str
) -> None:
    start = load_settings(
        _env(settings.db_path, SEED_ADMIN_PASSWORD=TEST_SEED_PASSWORD, SEED_ADMIN_DATE_OF_BIRTH=value)
    )

    with pytest.raises(ConfigError) as refused:
        create_application(start, clock)

    assert "SEED_ADMIN_DATE_OF_BIRTH" in str(refused.value)
    assert value not in str(refused.value)
    assert count_accounts(settings.db_path) == 0


@pytest.mark.ac("BR-1", "BR-19")
def test_creating_the_seed_account_trims_the_profile_values_and_defaults_the_blank_ones(
    settings: Settings, clock: FakeClock
) -> None:
    start = load_settings(
        _env(
            settings.db_path,
            SEED_ADMIN_PASSWORD=TEST_SEED_PASSWORD,
            SEED_ADMIN_FIRST_NAME=" Root ",
            SEED_ADMIN_LAST_NAME="  ",
            SEED_ADMIN_DATE_OF_BIRTH="1975-06-30",
        )
    )

    create_application(start, clock)

    row = read_user_row(settings.db_path, SEED_ADMIN_EMAIL)
    assert (row["first_name"], row["last_name"], row["date_of_birth"]) == ("Root", "Admin", "1975-06-30")
