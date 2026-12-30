"""SQLite access for the user-service: connections, transactions and migrations.

Settings follow docs/architecture/services/user-service.md, section 4:
WAL journal, busy timeout from configuration, foreign keys ON, synchronous NORMAL.
Write transactions start with BEGIN IMMEDIATE. Each request uses its own connection.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

from app.config import SEED_ADMIN_EMAIL

logger = logging.getLogger("user_service.db")

MIN_SQLITE_VERSION: Final = (3, 35, 0)  # UPDATE ... RETURNING needs 3.35 or later
_MIGRATION_FILE: Final = re.compile(r"^(?P<version>\d{4})_[a-z0-9_]+\.sql$")
SEED_FLAG_MIGRATION: Final = 3  # 0003_seed_admin_flag.sql (ADR-0011 decision 8)


class MigrationError(RuntimeError):
    """The database cannot be migrated safely, for example because it was written by a newer version."""


def backfill_seed_flag(conn: sqlite3.Connection) -> int:
    """Flag the ADMIN account holding the seed e-mail, once, in the transaction of migration 0003 (design 6.1, step 2).

    Only the account whose e-mail equals the seed e-mail (case-insensitive), whose role is ADMIN and which has no
    flag is changed, and only its flag (ADR-0011 sixth amendment, owner rule 3). A holder whose role is not ADMIN is
    not flagged; the seed step refuses the start for it. Runs inside the caller's BEGIN IMMEDIATE transaction, so the
    migration and the back-fill commit or roll back together. Returns the number of rows flagged. Never logs the e-mail.
    """
    cursor = conn.execute(
        "UPDATE users SET is_seed_admin = 1 WHERE email = ? COLLATE NOCASE AND role = 'ADMIN' AND is_seed_admin = 0",
        (SEED_ADMIN_EMAIL,),
    )
    flagged = int(cursor.rowcount)
    logger.info("Seed admin flag back-fill applied to %d account(s)", flagged)
    return flagged


# Steps that run in the same transaction as a migration, after its statements and before user_version is set.
POST_MIGRATION_STEPS: Final[dict[int, Callable[[sqlite3.Connection], object]]] = {
    SEED_FLAG_MIGRATION: backfill_seed_flag,
}


class Database:
    """Opens connections to one SQLite file owned by this service."""

    def __init__(self, path: Path, busy_timeout_ms: int) -> None:
        self._path = path
        self._busy_timeout_ms = busy_timeout_ms

    @property
    def path(self) -> Path:
        return self._path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self._path,
            timeout=self._busy_timeout_ms / 1000,
            isolation_level=None,  # explicit BEGIN/COMMIT only
            check_same_thread=True,
        )
        conn.row_factory = sqlite3.Row
        # PRAGMA values cannot be bound as parameters. They are integers from configuration.
        conn.execute(f"PRAGMA busy_timeout = {int(self._busy_timeout_ms)}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Connection for reads. No explicit write lock is taken (WAL readers)."""
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """One short write transaction. Takes the write lock at the start (BEGIN IMMEDIATE).

        Commits when the block finishes normally; rolls back on any exception.
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def initialise(self) -> None:
        """Create the directory, enable WAL and apply pending migrations."""
        check_sqlite_version()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            apply_migrations(conn, default_migrations_dir())
        finally:
            conn.close()

    def ping(self) -> None:
        """Raise sqlite3.Error if the database cannot be read."""
        with self.read() as conn:
            conn.execute("SELECT 1").fetchone()


def check_sqlite_version() -> None:
    if sqlite3.sqlite_version_info < MIN_SQLITE_VERSION:
        required = ".".join(str(part) for part in MIN_SQLITE_VERSION)
        raise RuntimeError(f"SQLite {required} or later is required, found {sqlite3.sqlite_version}")


def default_migrations_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "migrations"


def discover_migrations(directory: Path) -> list[tuple[int, Path]]:
    """Return (version, path) pairs in version order. Versions must be unique and contiguous from 1."""
    found: list[tuple[int, Path]] = []
    for entry in directory.iterdir():
        match = _MIGRATION_FILE.match(entry.name)
        if match is None:
            continue
        found.append((int(match.group("version")), entry))
    found.sort(key=lambda item: item[0])
    versions = [version for version, _ in found]
    if versions != list(range(1, len(versions) + 1)):
        raise RuntimeError(f"Migration versions must be unique and contiguous from 0001: {versions}")
    return found


def split_sql_statements(script: str) -> list[str]:
    """Split a migration script into single statements, using SQLite's own completeness check.

    executescript() would commit the open transaction before running, which would release the
    write lock taken by BEGIN IMMEDIATE. Each statement is therefore executed on its own.
    """
    statements: list[str] = []
    start = 0
    for index, char in enumerate(script):
        if char == ";" and sqlite3.complete_statement(script[start : index + 1]):
            statements.append(script[start : index + 1])
            start = index + 1
    tail = script[start:]
    if tail.strip():
        statements.append(tail)
    return statements


@contextmanager
def _immediate(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """A write transaction that takes the write lock first (BEGIN IMMEDIATE); rolled back on any error."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _read_version(conn: sqlite3.Connection) -> int:
    return int(conn.execute("PRAGMA user_version").fetchone()[0])


def _refuse_if_newer(current: int, highest: int) -> None:
    if current > highest:
        raise MigrationError(
            f"Database schema version {current} is newer than the highest migration known to this code "
            f"({highest}). Refusing to start."
        )


def _apply_one(conn: sqlite3.Connection, version: int, path: Path, highest: int) -> int:
    """Apply one migration in its own write transaction, with user_version read under the write lock."""
    try:
        with _immediate(conn):
            current = _read_version(conn)
            _refuse_if_newer(current, highest)
            if current >= version:
                return current  # applied by another process since the first check
            for statement in split_sql_statements(path.read_text(encoding="utf-8")):
                conn.execute(statement)
            step = POST_MIGRATION_STEPS.get(version)
            if step is not None:
                step(conn)  # same transaction: a failure rolls back the migration and leaves user_version unchanged
            conn.execute(f"PRAGMA user_version = {int(version)}")
    except MigrationError:
        raise
    except BaseException:
        logger.error("Migration %s failed; schema version left unchanged", path.name)
        raise
    logger.info("Applied migration %s", path.name)
    return version


def apply_migrations(conn: sqlite3.Connection, directory: Path) -> int:
    """Apply every migration newer than PRAGMA user_version. Returns the schema version after the run.

    Each migration runs in its own write transaction together with its user_version update, so a failed
    migration leaves earlier ones applied and its own version unchanged. user_version is read inside
    BEGIN IMMEDIATE, so the write lock is held before the version is trusted. A database whose version is
    newer than the highest migration known to this code is refused with MigrationError.
    Migration files must not contain BEGIN or COMMIT.
    """
    migrations = discover_migrations(directory)
    highest = migrations[-1][0] if migrations else 0
    with _immediate(conn):
        current = _read_version(conn)
        _refuse_if_newer(current, highest)
    for version, path in migrations:
        if version <= current:
            continue
        current = _apply_one(conn, version, path, highest)
    return current
