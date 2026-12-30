"""Migration and schema tests: the schema is reproducible from scratch, a restart does not re-apply migrations, a
concurrent start does not apply a migration twice, and the database-level CHECK constraints refuse values that the
application already refuses (design section 3)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from app import repository
from app.db import MIGRATIONS_DIR, Database, MigrationError, _migration_files, _split_statements

SCHEMA_VERSION = 3

PACKAGE_LIST_INDEXES = {
    "ix_packages_state": ["state", "created_at", "id"],
    "ix_packages_created": ["created_at", "id"],
}
BOOKING_INDEXES = {
    "ix_bookings_time": ["status", "starts_at"],
    "ix_bookings_user": ["user_id", "starts_at"],
}


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, isolation_level=None)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _index_columns(connection: sqlite3.Connection, table: str) -> dict[str, list[str]]:
    """The named indexes of a table and their columns in order (automatic indexes are left out)."""
    indexes: dict[str, list[str]] = {}
    for row in connection.execute(f"PRAGMA index_list({table})").fetchall():
        name = str(row[1])
        if name.startswith("ix_"):
            indexes[name] = [str(column[2]) for column in connection.execute(f"PRAGMA index_info({name})").fetchall()]
    return indexes


def _apply_file(connection: sqlite3.Connection, file_name: str, version: int) -> None:
    """Apply one migration file in one transaction and set the version, as the runner does (test setup only)."""
    statements = _split_statements((MIGRATIONS_DIR / file_name).read_text(encoding="utf-8"))
    connection.execute("BEGIN IMMEDIATE")
    for statement in statements:
        connection.execute(statement)
    connection.execute(f"PRAGMA user_version = {int(version)}")
    connection.execute("COMMIT")


def test_migrate_creates_the_schema_from_scratch_and_sets_the_version(tmp_path: Path) -> None:
    # Version 3 after migration 0003 (package list indexes, design section 3 revision 3).
    path = tmp_path / "fresh.sqlite3"
    Database(path, busy_timeout_ms=1000).migrate()
    connection = _connect(path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert {"packages", "bookings"} <= tables
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        connection.close()


def test_restart_does_not_reapply_migrations(tmp_path: Path) -> None:
    path = tmp_path / "restart.sqlite3"
    database = Database(path, busy_timeout_ms=1000)
    database.migrate()
    database.migrate()  # a second start must be a no-op
    connection = _connect(path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        connection.close()


def test_upgrade_from_version_1_keeps_every_booking_column_and_its_package_id_after_delete(tmp_path: Path) -> None:
    """Migration 0002 rebuilds bookings: every column of every existing row is copied unchanged, and a deleted
    package leaves package_id in place."""
    path = tmp_path / "upgrade.sqlite3"
    booking_id = "5a9e2b10-0c3d-4e5f-8a6b-444455556666"
    package_id = "3f0c6a52-7d1e-4b8a-9c2f-111122223333"
    connection = _connect(path)
    try:
        _apply_file(connection, "0001_initial.sql", 1)
        connection.execute(
            "INSERT INTO packages (id, name, description, price_units, duration_minutes, state, created_at, "
            "updated_at) VALUES (?, 'Yoga', 'd', 100, 60, 'PUBLISHED', 'x', 'x')",
            (package_id,),
        )
        connection.execute(
            "INSERT INTO bookings (id, user_id, package_id, package_name, package_description, package_price_units, "
            "package_discount_type, package_discount_value, package_duration_minutes, package_people_min, "
            "package_people_max, number_of_people, starts_at, ends_at, status, created_at, updated_at) "
            "VALUES (?, ?, ?, 'Yoga', 'd', 100, 'PERCENT', 10, 60, 1, 4, 2, '2027-01-18T13:00:00Z', "
            "'2027-01-18T14:00:00Z', 'ACTIVE', '2026-12-01T09:00:00Z', '2026-12-02T09:00:00Z')",
            (booking_id, "6b0f3c21-1d4e-4f60-9b7c-777788889999", package_id),
        )
        before: list[tuple[Any, ...]] = [
            tuple(row) for row in connection.execute("SELECT * FROM bookings ORDER BY id").fetchall()
        ]

        _apply_file(connection, "0002_keep_package_reference.sql", 2)

        after: list[tuple[Any, ...]] = [
            tuple(row) for row in connection.execute("SELECT * FROM bookings ORDER BY id").fetchall()
        ]
        assert len(before[0]) == 17  # all bookings columns of the design
        assert after == before
        assert _index_columns(connection, "bookings") == BOOKING_INDEXES
    finally:
        connection.close()

    Database(path, busy_timeout_ms=1000).migrate()

    connection = _connect(path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        connection.execute("DELETE FROM packages WHERE id = ?", (package_id,))
        row = connection.execute("SELECT package_id, package_name FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        assert tuple(row) == (package_id, "Yoga")
    finally:
        connection.close()


def test_migration_0003_creates_the_package_list_indexes_with_their_columns(tmp_path: Path) -> None:
    path = tmp_path / "indexes.sqlite3"
    Database(path, busy_timeout_ms=1000).migrate()
    connection = _connect(path)
    try:
        assert _index_columns(connection, "packages") == PACKAGE_LIST_INDEXES
    finally:
        connection.close()


def test_migration_0003_replaces_the_name_based_state_index_on_an_existing_database(tmp_path: Path) -> None:
    """A database at version 2 (with ix_packages_state (state, name)) is upgraded in place, not rebuilt."""
    path = tmp_path / "upgrade_0003.sqlite3"
    connection = _connect(path)
    try:
        _apply_file(connection, "0001_initial.sql", 1)
        _apply_file(connection, "0002_keep_package_reference.sql", 2)
        assert _index_columns(connection, "packages") == {"ix_packages_state": ["state", "name"]}
    finally:
        connection.close()

    Database(path, busy_timeout_ms=1000).migrate()

    connection = _connect(path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert _index_columns(connection, "packages") == PACKAGE_LIST_INDEXES
    finally:
        connection.close()


_KEYSET_PARAMS: tuple[Any, ...] = ("2027-01-01T12:00:00Z", "3f0c6a52-7d1e-4b8a-9c2f-111122223333", 10)
_FIRST_PARAMS: tuple[Any, ...] = (10,)


@pytest.mark.parametrize(
    ("statement", "params", "index"),
    [
        (repository._FIRST_PUBLISHED_SQL, _FIRST_PARAMS, "ix_packages_state"),
        (repository._AFTER_PUBLISHED_SQL, _KEYSET_PARAMS, "ix_packages_state"),
        (repository._FIRST_ALL_SQL, _FIRST_PARAMS, "ix_packages_created"),
        (repository._AFTER_ALL_SQL, _KEYSET_PARAMS, "ix_packages_created"),
    ],
    ids=["published-first", "published-after", "all-first", "all-after"],
)
def test_package_page_query_uses_its_index_and_needs_no_sort(
    tmp_path: Path, statement: str, params: tuple[Any, ...], index: str
) -> None:
    """The page query reads the list index in order: no temporary B-tree sort (design 4.1, migration 0003)."""
    path = tmp_path / "plan.sqlite3"
    Database(path, busy_timeout_ms=1000).migrate()
    connection = _connect(path)
    try:
        details = [str(row[3]) for row in connection.execute("EXPLAIN QUERY PLAN " + statement, params)]
    finally:
        connection.close()
    assert any(index in detail for detail in details), details
    assert not any("TEMP B-TREE" in detail for detail in details), details
    assert not any(detail == "SCAN packages" for detail in details), details


def test_concurrent_start_that_applied_the_migrations_first_is_skipped_inside_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two starts race. The second start applies every migration and commits before this start takes the write lock.

    This start must read the version inside its own BEGIN IMMEDIATE and skip the migrations. A version read before the
    lock (the old behaviour) would be 0 here, and the first CREATE TABLE would fail with "already exists".
    """
    path = tmp_path / "race.sqlite3"
    database = Database(path, busy_timeout_ms=1000)
    real_connect = database.connect
    fired = False

    class _ConnectionWithRacingStart:
        """Delegates to a real connection. Right before this start's first BEGIN IMMEDIATE, a second start runs."""

        def __init__(self, inner: sqlite3.Connection) -> None:
            self._inner = inner

        def execute(self, sql: str, parameters: Any = ()) -> sqlite3.Cursor:
            nonlocal fired
            if sql == "BEGIN IMMEDIATE" and not fired:
                fired = True
                Database(path, busy_timeout_ms=1000).migrate()
            return self._inner.execute(sql, parameters)

        def close(self) -> None:
            self._inner.close()

    monkeypatch.setattr(database, "connect", lambda: _ConnectionWithRacingStart(real_connect()))

    database.migrate()

    assert fired
    connection = _connect(path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert _index_columns(connection, "packages") == PACKAGE_LIST_INDEXES
    finally:
        connection.close()


def test_schema_refuses_invalid_package_state_and_inconsistent_discount(tmp_path: Path) -> None:
    path = tmp_path / "checks.sqlite3"
    Database(path, busy_timeout_ms=1000).migrate()
    connection = _connect(path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO packages (id, name, description, price_units, discount_type, discount_value, "
                "duration_minutes, state, created_at, updated_at) "
                "VALUES ('a', 'n', 'd', 100, NULL, 5, 60, 'DRAFT', 'x', 'x')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO packages (id, name, description, price_units, discount_type, discount_value, "
                "duration_minutes, state, created_at, updated_at) "
                "VALUES ('b', 'n', 'd', 100, 'FIXED', 101, 60, 'DRAFT', 'x', 'x')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO packages (id, name, description, price_units, duration_minutes, state, created_at, "
                "updated_at) VALUES ('c', 'n', 'd', 100, 61, 'DRAFT', 'x', 'x')"
            )
    finally:
        connection.close()


def test_migration_files_are_consecutive_and_named_correctly() -> None:
    files = _migration_files(MIGRATIONS_DIR)
    assert [version for version, _ in files] == list(range(1, len(files) + 1))


def test_gap_in_migration_versions_is_refused(tmp_path: Path) -> None:
    (tmp_path / "0001_a.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "0003_c.sql").write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(MigrationError, match="consecutive"):
        _migration_files(tmp_path)


def test_incomplete_statement_in_a_migration_is_refused() -> None:
    with pytest.raises(MigrationError, match="incomplete"):
        _split_statements("CREATE TABLE t (id INTEGER)")


def test_split_statements_keeps_each_statement_whole() -> None:
    script = "-- header; with semicolon\nCREATE TABLE a (x INTEGER);\nCREATE INDEX ix ON a (x);\n"
    statements = _split_statements(script)
    assert len(statements) == 2
    assert statements[1].startswith("CREATE INDEX")
