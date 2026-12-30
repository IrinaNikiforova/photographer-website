"""SQLite access for the photo-service: connections, short write transactions and migrations.

Settings follow overview section 3.8 and the user-service design section 4: WAL journal, foreign keys ON, busy
timeout from configuration. Write transactions start with BEGIN IMMEDIATE and are kept short. Each use opens its own
connection. Migrations are versioned with PRAGMA user_version and applied in order at start-up.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

logger = logging.getLogger("photo_service.db")

MIN_SQLITE_VERSION: Final = (3, 35, 0)
_MIGRATION_FILE: Final = re.compile(r"^(?P<version>\d{4})_[a-z0-9_]+\.sql$")


class MigrationError(RuntimeError):
    """The database cannot be migrated safely, for example because it was written by a newer version."""


class Database:
    """Opens connections to the one SQLite file owned by this service."""

    def __init__(self, path: Path, busy_timeout_ms: int, migrations_dir: Path | None = None) -> None:
        self._path = path
        self._busy_timeout_ms = busy_timeout_ms
        self._migrations_dir = migrations_dir or default_migrations_dir()

    @property
    def path(self) -> Path:
        return self._path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self._path,
            timeout=self._busy_timeout_ms / 1000,
            isolation_level=None,  # explicit BEGIN and COMMIT only
            check_same_thread=True,
        )
        conn.row_factory = sqlite3.Row
        # PRAGMA values cannot be bound as parameters. The busy timeout is an integer from configuration.
        conn.execute(f"PRAGMA busy_timeout = {int(self._busy_timeout_ms)}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """A connection for reads. No write lock is taken."""
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """One short write transaction. Takes the write lock at the start; commits on success, rolls back on error."""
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
        """Create the directory, enable WAL and apply pending migrations. Raises MigrationError when unsafe."""
        if sqlite3.sqlite_version_info < MIN_SQLITE_VERSION:
            required = ".".join(str(part) for part in MIN_SQLITE_VERSION)
            raise MigrationError(f"SQLite {required} or later is required, found {sqlite3.sqlite_version}")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            apply_migrations(conn, self._migrations_dir)
        finally:
            conn.close()

    def ping(self) -> None:
        """Raise sqlite3.Error if the database cannot be read."""
        with self.read() as conn:
            conn.execute("SELECT 1").fetchone()


def default_migrations_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "migrations"


def discover_migrations(directory: Path) -> list[tuple[int, Path]]:
    """(version, path) pairs in version order. Versions must be unique and contiguous from 1."""
    found: list[tuple[int, Path]] = []
    for entry in directory.iterdir():
        match = _MIGRATION_FILE.match(entry.name)
        if match is None:
            continue
        found.append((int(match.group("version")), entry))
    found.sort(key=lambda item: item[0])
    versions = [version for version, _ in found]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError("migration versions must be unique and contiguous from 0001")
    return found


def apply_migrations(conn: sqlite3.Connection, directory: Path) -> None:
    """Apply each migration newer than PRAGMA user_version, one transaction per migration."""
    migrations = discover_migrations(directory)
    current = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if current > len(migrations):
        raise MigrationError(f"database schema version {current} is newer than this service supports")
    for version, path in migrations:
        if version <= current:
            continue
        sql = path.read_text(encoding="utf-8")
        script = f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version = {int(version)};\nCOMMIT;"
        try:
            conn.executescript(script)
        except sqlite3.Error as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise MigrationError(f"migration {path.name} failed: {exc}") from exc
        logger.info("Applied migration %s", path.name)
