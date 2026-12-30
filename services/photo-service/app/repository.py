"""SQL access for photos and likes. Statements are parameterised; the caller owns the connection and transaction.

Visibility (photo-service design section 2 and 5.5): a USER sees photos whose selected_user_id is the caller; an ADMIN
sees photos they uploaded. The clause text is chosen from a fixed mapping by role, never from request data.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Final

from app.auth import Caller, Role
from app.media import ContentType
from app.paging import Cursor

_VISIBLE: Final[dict[Role, str]] = {
    Role.USER: "p.selected_user_id = :caller",
    Role.ADMIN: "p.uploaded_by_user_id = :caller",
}
_VIEW_COLUMNS: Final = """
    p.id, p.uploaded_by_user_id, p.selected_user_id, p.name, p.storage_key, p.content_type, p.size_bytes,
    p.uploaded_at, p.updated_at,
    EXISTS (SELECT 1 FROM photo_likes m WHERE m.photo_id = p.id AND m.user_id = :caller) AS liked_by_me,
    (SELECT COUNT(*) FROM photo_likes c WHERE c.photo_id = p.id) AS like_count
"""


@dataclass(frozen=True)
class PhotoRecord:
    id: str
    uploaded_by_user_id: str
    selected_user_id: str | None
    name: str
    storage_key: str
    content_type: ContentType
    size_bytes: int
    uploaded_at: str
    updated_at: str


@dataclass(frozen=True)
class PhotoView:
    """A photo as read for one caller: the record plus the caller-specific like fields."""

    photo: PhotoRecord
    liked_by_me: bool
    like_count: int


@dataclass(frozen=True)
class LikedPhotoRow:
    photo_id: str
    name: str
    uploaded_at: str


def _record(row: sqlite3.Row) -> PhotoRecord:
    return PhotoRecord(
        id=str(row["id"]),
        uploaded_by_user_id=str(row["uploaded_by_user_id"]),
        selected_user_id=None if row["selected_user_id"] is None else str(row["selected_user_id"]),
        name=str(row["name"]),
        storage_key=str(row["storage_key"]),
        content_type=ContentType(row["content_type"]),
        size_bytes=int(row["size_bytes"]),
        uploaded_at=str(row["uploaded_at"]),
        updated_at=str(row["updated_at"]),
    )


def _view(row: sqlite3.Row) -> PhotoView:
    return PhotoView(photo=_record(row), liked_by_me=bool(row["liked_by_me"]), like_count=int(row["like_count"]))


def _cursor_clause(cursor: Cursor | None) -> str:
    if cursor is None:
        return ""
    return " AND (p.uploaded_at < :cursor_at OR (p.uploaded_at = :cursor_at AND p.id < :cursor_id))"


def _cursor_params(cursor: Cursor | None) -> dict[str, str]:
    if cursor is None:
        return {}
    return {"cursor_at": cursor.uploaded_at, "cursor_id": cursor.item_id}


def find_record(conn: sqlite3.Connection, photo_id: str) -> PhotoRecord | None:
    row = conn.execute(
        "SELECT id, uploaded_by_user_id, selected_user_id, name, storage_key, content_type, size_bytes,"
        " uploaded_at, updated_at FROM photos WHERE id = ?",
        (photo_id,),
    ).fetchone()
    return None if row is None else _record(row)


def find_view(conn: sqlite3.Connection, photo_id: str, caller: Caller) -> PhotoView | None:
    """The photo with the caller's like fields, or None. Visibility is decided by the service, not here."""
    row = conn.execute(
        f"SELECT {_VIEW_COLUMNS} FROM photos p WHERE p.id = :photo_id",  # noqa: S608 (constant columns only)
        {"caller": caller.id, "photo_id": photo_id},
    ).fetchone()
    return None if row is None else _view(row)


def insert_photo(conn: sqlite3.Connection, record: PhotoRecord) -> None:
    conn.execute(
        "INSERT INTO photos (id, uploaded_by_user_id, selected_user_id, name, storage_key, content_type, size_bytes,"
        " uploaded_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            record.id,
            record.uploaded_by_user_id,
            record.selected_user_id,
            record.name,
            record.storage_key,
            str(record.content_type),
            record.size_bytes,
            record.uploaded_at,
            record.updated_at,
        ),
    )


def list_page(conn: sqlite3.Connection, caller: Caller, cursor: Cursor | None, limit: int) -> list[PhotoView]:
    """Visible photos, newest first (uploaded_at, then id, both descending), after the cursor."""
    sql = (
        f"SELECT {_VIEW_COLUMNS} FROM photos p WHERE {_VISIBLE[caller.role]}"  # noqa: S608 (constant clause)
        + _cursor_clause(cursor)
        + " ORDER BY p.uploaded_at DESC, p.id DESC LIMIT :limit"
    )
    params = {"caller": caller.id, "limit": limit, **_cursor_params(cursor)}
    return [_view(row) for row in conn.execute(sql, params).fetchall()]


def neighbour_newer(conn: sqlite3.Connection, caller: Caller, record: PhotoRecord) -> PhotoView | None:
    """The visible photo just before this one in the order (newer). None at the first photo."""
    sql = (
        f"SELECT {_VIEW_COLUMNS} FROM photos p WHERE {_VISIBLE[caller.role]}"  # noqa: S608 (constant clause)
        " AND (p.uploaded_at > :at OR (p.uploaded_at = :at AND p.id > :item_id))"
        " ORDER BY p.uploaded_at ASC, p.id ASC LIMIT 1"
    )
    row = conn.execute(sql, _anchor(caller, record)).fetchone()
    return None if row is None else _view(row)


def neighbour_older(conn: sqlite3.Connection, caller: Caller, record: PhotoRecord) -> PhotoView | None:
    """The visible photo just after this one in the order (older). None at the last photo."""
    sql = (
        f"SELECT {_VIEW_COLUMNS} FROM photos p WHERE {_VISIBLE[caller.role]}"  # noqa: S608 (constant clause)
        " AND (p.uploaded_at < :at OR (p.uploaded_at = :at AND p.id < :item_id))"
        " ORDER BY p.uploaded_at DESC, p.id DESC LIMIT 1"
    )
    row = conn.execute(sql, _anchor(caller, record)).fetchone()
    return None if row is None else _view(row)


def _anchor(caller: Caller, record: PhotoRecord) -> dict[str, str]:
    return {"caller": caller.id, "at": record.uploaded_at, "item_id": record.id}


def replace_file(
    conn: sqlite3.Connection,
    photo_id: str,
    storage_key: str,
    content_type: ContentType,
    size_bytes: int,
    updated_at: str,
    name: str | None,
) -> int:
    """Point the photo at a new file. A name of None keeps the current name. Returns the rows changed (0 or 1)."""
    cursor = conn.execute(
        "UPDATE photos SET storage_key = ?, content_type = ?, size_bytes = ?, updated_at = ?,"
        " name = COALESCE(?, name) WHERE id = ?",
        (storage_key, str(content_type), size_bytes, updated_at, name, photo_id),
    )
    return int(cursor.rowcount)


def update_selection_and_name(
    conn: sqlite3.Connection,
    photo_id: str,
    selected_user_id: str | None,
    name: str | None,
    updated_at: str,
) -> int:
    """Set the selected user and, when given, the name. Returns the rows changed (0 or 1)."""
    cursor = conn.execute(
        "UPDATE photos SET selected_user_id = ?, name = COALESCE(?, name), updated_at = ? WHERE id = ?",
        (selected_user_id, name, updated_at, photo_id),
    )
    return int(cursor.rowcount)


def delete_likes(conn: sqlite3.Connection, photo_id: str) -> None:
    conn.execute("DELETE FROM photo_likes WHERE photo_id = ?", (photo_id,))


def delete_photo(conn: sqlite3.Connection, photo_id: str) -> int:
    cursor = conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    return int(cursor.rowcount)


def insert_like(conn: sqlite3.Connection, photo_id: str, user_id: str, created_at: str) -> bool:
    """Record a like. Returns True when a new like was inserted, False when the like already existed."""
    cursor = conn.execute(
        "INSERT INTO photo_likes (photo_id, user_id, created_at) VALUES (?, ?, ?)"
        " ON CONFLICT (photo_id, user_id) DO NOTHING",
        (photo_id, user_id, created_at),
    )
    return int(cursor.rowcount) == 1


def delete_like(conn: sqlite3.Connection, photo_id: str, user_id: str) -> None:
    conn.execute("DELETE FROM photo_likes WHERE photo_id = ? AND user_id = ?", (photo_id, user_id))


def count_likes(conn: sqlite3.Connection, photo_id: str) -> int:
    row = conn.execute("SELECT COUNT(*) FROM photo_likes WHERE photo_id = ?", (photo_id,)).fetchone()
    return int(row[0])


def liked_photos_page(
    conn: sqlite3.Connection,
    uploader_id: str,
    liker_id: str,
    cursor: Cursor | None,
    limit: int,
) -> list[LikedPhotoRow]:
    """Photos uploaded by uploader_id that liker_id liked, newest first. Only the uploader's own photos."""
    # The concatenated fragments are constants; all values are bound parameters.
    sql = (
        "SELECT p.id, p.name, p.uploaded_at FROM photo_likes l JOIN photos p ON p.id = l.photo_id"  # noqa: S608
        " WHERE p.uploaded_by_user_id = :uploader AND l.user_id = :liker"
        + _cursor_clause(cursor)
        + " ORDER BY p.uploaded_at DESC, p.id DESC LIMIT :limit"
    )
    params = {"uploader": uploader_id, "liker": liker_id, "limit": limit, **_cursor_params(cursor)}
    rows = conn.execute(sql, params).fetchall()
    return [
        LikedPhotoRow(photo_id=str(row["id"]), name=str(row["name"]), uploaded_at=str(row["uploaded_at"]))
        for row in rows
    ]


def all_storage_keys(conn: sqlite3.Connection) -> set[str]:
    return {str(row[0]) for row in conn.execute("SELECT storage_key FROM photos").fetchall()}
