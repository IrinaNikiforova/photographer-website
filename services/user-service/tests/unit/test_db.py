"""SQLite schema, migrations and connection settings (design section 3 and 4; ADR-0002)."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from app.db import (
    Database,
    MigrationError,
    apply_migrations,
    default_migrations_dir,
    discover_migrations,
    split_sql_statements,
)
from app.repository import DuplicateEmailError, UserRecord, insert_user, is_unique_email_violation


def _fresh_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "db.sqlite3", busy_timeout_ms=5000)
    db.initialise()
    return db


@pytest.mark.ac("ADR-0002")
def test_migrations_create_the_schema_from_an_empty_file(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    with db.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    assert {"users", "auth_tokens"} <= tables
    assert {"ux_users_email_nocase", "ix_auth_tokens_user", "ix_auth_tokens_expires"} <= indexes
    assert "address" not in columns


@pytest.mark.ac("OQ-009", "AC-38")
def test_migration_0002_drops_address_and_keeps_the_other_rows(tmp_path: Path) -> None:
    """A version 1 database with an account and an address is migrated: the column goes, the account stays."""
    db = Database(tmp_path / "old.sqlite3", busy_timeout_ms=5000)
    raw = sqlite3.connect(db.path)
    try:
        raw.executescript((default_migrations_dir() / "0001_initial_schema.sql").read_text(encoding="utf-8"))
        raw.execute("PRAGMA user_version = 1")
        raw.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, address, role, "
            "account_status, failed_login_attempts, created_at, updated_at) "
            "VALUES ('11111111-1111-4111-8111-111111111111', 'old@example.com', 'hash', 'Old', 'Person', "
            "'1990-05-17', '1 Example Street', 'USER', 'ACTIVE', 0, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
        )
        raw.commit()
    finally:
        raw.close()
    db.initialise()
    with db.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        row = conn.execute("SELECT email, first_name FROM users").fetchall()
    assert "address" not in columns
    assert [tuple(item) for item in row] == [("old@example.com", "Old")]


@pytest.mark.ac("ADR-0002")
def test_initialise_twice_is_harmless(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    db.initialise()
    with db.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3


@pytest.mark.ac("ADR-0002")
def test_connections_use_wal_foreign_keys_and_busy_timeout(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    with db.read() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000


@pytest.mark.ac("BR-7", "OQ-006")
def test_email_uniqueness_is_case_insensitive_and_reported_as_unique_violation(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    with db.write() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, role, "
            "account_status, failed_login_attempts, created_at, updated_at) "
            "VALUES ('1', 'Ann@Example.com', 'h', 'A', 'B', '1990-01-01', 'USER', 'ACTIVE', 0, 't', 't')"
        )
    with pytest.raises(sqlite3.IntegrityError) as info, db.write() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, role, "
            "account_status, failed_login_attempts, created_at, updated_at) "
            "VALUES ('2', 'ann@example.COM', 'h', 'A', 'B', '1990-01-01', 'USER', 'ACTIVE', 0, 't', 't')"
        )
    assert is_unique_email_violation(info.value) is True


@pytest.mark.ac("BR-7", "ADR-0010")
def test_insert_maps_only_the_unique_email_violation_to_duplicate_email(tmp_path: Path) -> None:
    """The repository maps the e-mail index violation for the write paths, and nothing else."""
    db = _fresh_db(tmp_path)
    with db.write() as conn:
        insert_user(conn, _record("11111111-1111-4111-8111-111111111111", "dup@example.com"))
    with pytest.raises(DuplicateEmailError), db.write() as conn:
        insert_user(conn, _record("22222222-2222-4222-8222-222222222222", "DUP@example.com"))
    with pytest.raises(sqlite3.IntegrityError) as info, db.write() as conn:
        insert_user(conn, replace(_record("33333333-3333-4333-8333-333333333333", "other@example.com"), role="ROOT"))
    assert not isinstance(info.value, DuplicateEmailError)


def _record(user_id: str, email: str) -> UserRecord:
    return UserRecord(
        id=user_id,
        email=email,
        password_hash="$argon2id$placeholder",
        first_name="Ann",
        last_name="Example",
        date_of_birth="1990-05-17",
        phone_number=None,
        role="USER",
        account_status="ACTIVE",
        failed_login_attempts=0,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


@pytest.mark.ac("BR-35", "BR-40")
def test_check_constraints_reject_unknown_roles_and_statuses(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    with pytest.raises(sqlite3.IntegrityError), db.write() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, role, "
            "account_status, failed_login_attempts, created_at, updated_at) "
            "VALUES ('3', 'x@y.zz', 'h', 'A', 'B', '1990-01-01', 'GUEST', 'ACTIVE', 0, 't', 't')"
        )


@pytest.mark.ac("ADR-0003")
def test_tokens_must_reference_an_existing_user(tmp_path: Path) -> None:
    db = _fresh_db(tmp_path)
    with pytest.raises(sqlite3.IntegrityError), db.write() as conn:
        conn.execute(
            "INSERT INTO auth_tokens (token_hash, user_id, created_at, expires_at) VALUES ('h', 'missing', 't', 't')"
        )


@pytest.mark.ac("ADR-0002")
def test_failed_migration_is_rolled_back_and_version_is_unchanged(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "0001_ok.sql").write_text("CREATE TABLE first_table (id INTEGER);\n", encoding="utf-8")
    (migrations / "0002_broken.sql").write_text(
        "CREATE TABLE second_table (id INTEGER);\nSELECT * FROM does_not_exist;\n", encoding="utf-8"
    )
    conn = sqlite3.connect(tmp_path / "broken.sqlite3", isolation_level=None)
    try:
        with pytest.raises(sqlite3.Error):
            apply_migrations(conn, migrations)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert "first_table" in names
        assert "second_table" not in names
        assert conn.in_transaction is False
    finally:
        conn.close()


@pytest.mark.ac("ADR-0002")
def test_migration_versions_must_be_contiguous(tmp_path: Path) -> None:
    (tmp_path / "0001_a.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "0003_c.sql").write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(RuntimeError):
        discover_migrations(tmp_path)


@pytest.mark.ac("ADR-0002")
def test_shipped_migrations_are_discovered_in_order() -> None:
    found = discover_migrations(default_migrations_dir())
    assert [version for version, _ in found] == [1, 2, 3]


@pytest.mark.ac("ADR-0002")
def test_database_with_a_newer_schema_version_is_refused_and_left_unchanged(tmp_path: Path) -> None:
    # The highest shipped migration is 3 (0003_seed_admin_flag.sql), so a version 4 database is newer than this code.
    db = _fresh_db(tmp_path)
    with db.write() as conn:
        conn.execute("PRAGMA user_version = 4")
    with pytest.raises(MigrationError, match="newer"):
        db.initialise()
    with db.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 4
        assert conn.in_transaction is False


@pytest.mark.ac("ADR-0002")
def test_migration_waits_for_the_write_lock_before_reading_the_version(tmp_path: Path) -> None:
    """BEGIN IMMEDIATE comes first: while another writer holds the lock, nothing is read or changed."""
    path = tmp_path / "locked.sqlite3"
    holder = sqlite3.connect(path, isolation_level=None, timeout=0.1)
    holder.execute("CREATE TABLE placeholder (id INTEGER)")
    holder.execute("BEGIN IMMEDIATE")
    migrator = sqlite3.connect(path, isolation_level=None, timeout=0.1)
    try:
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            apply_migrations(migrator, default_migrations_dir())
        assert migrator.in_transaction is False
    finally:
        migrator.close()
        holder.execute("ROLLBACK")
        holder.close()
    check = sqlite3.connect(path)
    try:
        assert check.execute("PRAGMA user_version").fetchone()[0] == 0
    finally:
        check.close()


@pytest.mark.ac("ADR-0002")
def test_split_sql_statements_keeps_semicolons_inside_literals_and_triggers() -> None:
    script = (
        "CREATE TABLE t (a TEXT DEFAULT 'x;y');\n"
        "-- a comment; with a semicolon\n"
        "CREATE TRIGGER t_ins AFTER INSERT ON t BEGIN SELECT 1; SELECT 2; END;\n"
        "INSERT INTO t (a) VALUES ('p;q');\n"
    )
    statements = split_sql_statements(script)
    assert len(statements) == 3
    conn = sqlite3.connect(":memory:", isolation_level=None)
    try:
        for statement in statements:
            conn.execute(statement)
        assert conn.execute("SELECT a FROM t").fetchall() == [("p;q",)]
    finally:
        conn.close()
