"""SQL access for the users and auth_tokens tables. All statements are parameterized."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Final

USER_COLUMNS: Final = (
    "id, email, password_hash, first_name, last_name, date_of_birth, phone_number, "
    "role, account_status, failed_login_attempts, created_at, updated_at, is_seed_admin"
)

UNIQUE_EMAIL_INDEX: Final = "ux_users_email_nocase"


@dataclass(frozen=True)
class UserRecord:
    """A users row. Internal to the service; views decide what is returned."""

    id: str
    email: str
    password_hash: str
    first_name: str
    last_name: str
    date_of_birth: str
    phone_number: str | None
    role: str
    account_status: str
    failed_login_attempts: int
    created_at: str
    updated_at: str
    is_seed_admin: bool = False  # internal flag (ADR-0011 decision 8); never in a view or a request

    @property
    def is_active(self) -> bool:
        return self.account_status == "ACTIVE"


def _to_record(row: sqlite3.Row) -> UserRecord:
    return UserRecord(
        id=row["id"],
        email=row["email"],
        password_hash=row["password_hash"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        date_of_birth=row["date_of_birth"],
        phone_number=row["phone_number"],
        role=row["role"],
        account_status=row["account_status"],
        failed_login_attempts=row["failed_login_attempts"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        is_seed_admin=bool(row["is_seed_admin"]),
    )


class DuplicateEmailError(Exception):
    """A write would give two accounts the same e-mail (case-insensitive unique index, BR-7).

    Raised only by insert_user and replace_user_profile. The service decides the answer per flow
    (ADR-0010): a success-shaped response for self-registration and e-mail change, 409 for admin creation.
    """


def is_unique_email_violation(exc: sqlite3.IntegrityError) -> bool:
    """True when an IntegrityError comes from the case-insensitive email index."""
    message = str(exc)
    return UNIQUE_EMAIL_INDEX in message or "users.email" in message


def find_user_by_id(conn: sqlite3.Connection, user_id: str) -> UserRecord | None:
    row = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE id = ?",  # noqa: S608 - column list is a constant
        (user_id,),
    ).fetchone()
    return None if row is None else _to_record(row)


def find_seed_admin(conn: sqlite3.Connection) -> UserRecord | None:
    """The account carrying the seed flag, if any (ADR-0011 decision 8). The flag, not the e-mail, identifies it."""
    row = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE is_seed_admin = 1",  # noqa: S608 - column list is a constant
    ).fetchone()
    return None if row is None else _to_record(row)


def find_user_by_email(conn: sqlite3.Connection, email: str) -> UserRecord | None:
    row = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE email = ? COLLATE NOCASE",  # noqa: S608
        (email,),
    ).fetchone()
    return None if row is None else _to_record(row)


def find_user_for_token(conn: sqlite3.Connection, token_hash: str, now: str) -> UserRecord | None:
    """Validate a token in one query: the token must be unexpired and the account ACTIVE (ADR-0003).

    Role and status are read from users on every call and never copied into the token.
    """
    row = conn.execute(
        "SELECT u.id, u.email, u.password_hash, u.first_name, u.last_name, u.date_of_birth, "
        "u.phone_number, u.role, u.account_status, u.failed_login_attempts, "
        "u.created_at, u.updated_at, u.is_seed_admin "
        "FROM auth_tokens t JOIN users u ON u.id = t.user_id "
        "WHERE t.token_hash = ? AND t.expires_at > ? AND u.account_status = 'ACTIVE'",
        (token_hash, now),
    ).fetchone()
    return None if row is None else _to_record(row)


def insert_user(conn: sqlite3.Connection, user: UserRecord) -> None:
    """Insert a new account.

    Raises DuplicateEmailError when the unique e-mail index rejects the row. Other integrity errors propagate.
    """
    try:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, first_name, last_name, date_of_birth, "
            "phone_number, role, account_status, failed_login_attempts, created_at, updated_at, is_seed_admin) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user.id,
                user.email,
                user.password_hash,
                user.first_name,
                user.last_name,
                user.date_of_birth,
                user.phone_number,
                user.role,
                user.account_status,
                user.failed_login_attempts,
                user.created_at,
                user.updated_at,
                int(user.is_seed_admin),
            ),
        )
    except sqlite3.IntegrityError as exc:
        if is_unique_email_violation(exc):
            raise DuplicateEmailError(str(exc)) from exc
        raise


def replace_user_profile(conn: sqlite3.Connection, user: UserRecord) -> int:
    """Write every mutable column of an account, read and merged by the caller inside the write lock.

    Returns the number of rows changed. Raises DuplicateEmailError when the unique e-mail index rejects the row.
    Other integrity errors propagate.
    """
    try:
        cursor = conn.execute(
            "UPDATE users SET email = ?, first_name = ?, last_name = ?, date_of_birth = ?, "
            "phone_number = ?, role = ?, account_status = ?, "
            "failed_login_attempts = ?, updated_at = ? WHERE id = ?",
            (
                user.email,
                user.first_name,
                user.last_name,
                user.date_of_birth,
                user.phone_number,
                user.role,
                user.account_status,
                user.failed_login_attempts,
                user.updated_at,
                user.id,
            ),
        )
    except sqlite3.IntegrityError as exc:
        if is_unique_email_violation(exc):
            raise DuplicateEmailError(str(exc)) from exc
        raise
    return cursor.rowcount


def delete_user(conn: sqlite3.Connection, user_id: str) -> int:
    """Hard delete of an account (ADR-0011). Its auth_tokens rows go by ON DELETE CASCADE (foreign_keys is ON)."""
    cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return cursor.rowcount


def update_password_hash(conn: sqlite3.Connection, user_id: str, password_hash: str, now: str) -> int:
    cursor = conn.execute(
        "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
        (password_hash, now, user_id),
    )
    return cursor.rowcount


def increment_failed_login(conn: sqlite3.Connection, user_id: str, now: str, threshold: int) -> tuple[int, str] | None:
    """Atomically count one wrong password on an ACTIVE account (design section 4, rule 4).

    Returns (new counter, new status) or None when the account is not ACTIVE (no change made).
    `threshold` is the lockout count from BR-35 (3, fixed by the owner). The seed admin is never locked by this
    count (BR-67, owner answer to OQ-105, 2026-12-01): its counter still moves, but its status stays ACTIVE.
    """
    rows = conn.execute(
        "UPDATE users "
        "SET failed_login_attempts = failed_login_attempts + 1, "
        "    account_status = CASE WHEN failed_login_attempts + 1 >= ? AND is_seed_admin = 0 "
        "                          THEN 'BLOCKED' ELSE account_status END, "
        "    updated_at = ? "
        "WHERE id = ? AND account_status = 'ACTIVE' "
        "RETURNING failed_login_attempts, account_status",
        (threshold, now, user_id),
    ).fetchall()
    if not rows:
        return None
    return int(rows[0]["failed_login_attempts"]), str(rows[0]["account_status"])


def complete_login(
    conn: sqlite3.Connection,
    *,
    user_id: str,
    expected_hash: str,
    new_hash: str,
    now: str,
) -> int:
    """Reset the counter, store a rehashed password if any, and require the same hash and an ACTIVE status.

    Returns 1 when the login may continue. Returns 0 when the account was blocked or its password
    changed after the check, in which case the caller must not issue a token.
    """
    cursor = conn.execute(
        "UPDATE users SET failed_login_attempts = 0, password_hash = ?, updated_at = ? "
        "WHERE id = ? AND account_status = 'ACTIVE' AND password_hash = ?",
        (new_hash, now, user_id, expected_hash),
    )
    return cursor.rowcount


def count_other_active_admins(conn: sqlite3.Connection, exclude_user_id: str) -> int:
    """Count ACTIVE ADMIN accounts other than the given one (BR-54). Run inside the write transaction."""
    row = conn.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'ADMIN' AND account_status = 'ACTIVE' AND id <> ?",
        (exclude_user_id,),
    ).fetchone()
    return int(row[0])


def delete_expired_tokens(conn: sqlite3.Connection, now: str) -> None:
    """Purge expired token rows. This is the only token deletion outside account removal (ADR-0016)."""
    conn.execute("DELETE FROM auth_tokens WHERE expires_at <= ?", (now,))


def insert_token(
    conn: sqlite3.Connection,
    *,
    token_hash: str,
    user_id: str,
    created_at: str,
    expires_at: str,
) -> None:
    conn.execute(
        "INSERT INTO auth_tokens (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token_hash, user_id, created_at, expires_at),
    )
