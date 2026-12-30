"""SQLite access: connections with the required pragmas, versioned migrations, and short write transactions.

Journal mode WAL, foreign keys on, busy timeout from configuration (overview 3.8). Write transactions take the write
lock at the start with BEGIN IMMEDIATE (design 6.2 step 6).
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

logger = logging.getLogger("catalog_booking_service.db")

MIGRATIONS_DIR: Final = Path(__file__).resolve().parent.parent / "migrations"
_MIGRATION_NAME: Final = re.compile(r"(\d{4})_[a-z0-9_]+\.sql")


class MigrationError(RuntimeError):
    """Raised when the migration files or the database version cannot be applied safely."""


def _migration_files(directory: Path) -> list[tuple[int, Path]]:
    found: list[tuple[int, Path]] = []
    for path in sorted(directory.glob("*.sql")):
        match = _MIGRATION_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationError(f"migration file name is not NNNN_name.sql: {path.name}")
        found.append((int(match.group(1)), path))
    versions = [version for version, _ in found]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError("migration versions must be consecutive from 0001")
    return found


class Database:
    """Creates connections to one SQLite file. Each request uses its own connection and closes it."""

    def __init__(self, path: Path, busy_timeout_ms: int) -> None:
        self._path = path
        self._busy_timeout_ms = busy_timeout_ms

    @property
    def path(self) -> Path:
        return self._path

    def connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(
            self._path,
            timeout=self._busy_timeout_ms / 1000,
            isolation_level=None,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {int(self._busy_timeout_ms)}")
        return connection

    def migrate(self) -> None:
        """Apply every migration newer than PRAGMA user_version, each in its own transaction.

        The version is read inside the write lock (BEGIN IMMEDIATE) of each migration, not before it, so two starts
        that run at the same time cannot both apply the same migration: the second one waits for the lock and then
        sees the version the first one wrote, and skips it.
        """
        connection = self.connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            for version, path in _migration_files(MIGRATIONS_DIR):
                self._apply(connection, version, path)
        finally:
            connection.close()

    def _apply(self, connection: sqlite3.Connection, version: int, path: Path) -> None:
        """Apply one migration if its version is above the database version, inside one locked transaction."""
        statements = _split_statements(path.read_text(encoding="utf-8"))
        connection.execute("BEGIN IMMEDIATE")
        try:
            current = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > current:
                logger.info("applying migration %s", path.name)
                for statement in statements:
                    connection.execute(statement)
                connection.execute(f"PRAGMA user_version = {int(version)}")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        connection.execute("COMMIT")


def _split_statements(script: str) -> list[str]:
    """Split a migration script into complete SQL statements, using SQLite's own completeness check."""
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    if buffer.strip():
        raise MigrationError("migration script ends with an incomplete statement")
    return statements


@contextmanager
def write_transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """A short write transaction. The write lock is taken at BEGIN; any exception rolls the transaction back."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")
