"""Unit tests for the photo and like queries against a real SQLite file (REQ-002 BR-5, BR-15 to BR-19, BR-23)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from app import repository as repo
from app.auth import Caller, Role
from app.db import Database
from app.media import ContentType
from app.paging import PAGE_SIZE, Cursor
from app.repository import PhotoRecord

ADMIN = str(uuid.UUID(int=1))
OTHER_ADMIN = str(uuid.UUID(int=2))
MEMBER = str(uuid.UUID(int=3))
OTHER_MEMBER = str(uuid.UUID(int=4))
ADMIN_CALLER = Caller(id=ADMIN, role=Role.ADMIN)
MEMBER_CALLER = Caller(id=MEMBER, role=Role.USER)


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Database]:
    database = Database(tmp_path / "photo-service.sqlite3", busy_timeout_ms=5000)
    database.initialise()
    yield database


def _stamp(second: int) -> str:
    return f"2026-12-10T12:00:{second:02d}.000Z"


def _add(
    db: Database,
    second: int,
    *,
    uploader: str = ADMIN,
    selected: str | None = MEMBER,
    name: str | None = None,
) -> PhotoRecord:
    record = PhotoRecord(
        id=str(uuid.uuid4()),
        uploaded_by_user_id=uploader,
        selected_user_id=selected,
        name=name or f"photo {second}",
        storage_key=f"{uuid.uuid4()}.jpg",
        content_type=ContentType.JPEG,
        size_bytes=10,
        uploaded_at=_stamp(second),
        updated_at=_stamp(second),
    )
    with db.write() as conn:
        repo.insert_photo(conn, record)
    return record


@pytest.mark.ac("AC-9", "AC-10")
def test_a_like_is_recorded_once_and_removing_an_absent_like_is_harmless(db: Database) -> None:
    photo = _add(db, 1)
    with db.write() as conn:
        assert repo.insert_like(conn, photo.id, MEMBER, _stamp(2)) is True
    with db.write() as conn:
        assert repo.insert_like(conn, photo.id, MEMBER, _stamp(3)) is False
    with db.read() as conn:
        assert repo.count_likes(conn, photo.id) == 1
    with db.write() as conn:
        repo.delete_like(conn, photo.id, MEMBER)
        repo.delete_like(conn, photo.id, MEMBER)
    with db.read() as conn:
        assert repo.count_likes(conn, photo.id) == 0


@pytest.mark.ac("AC-19")
def test_deleting_a_photo_removes_its_likes(db: Database) -> None:
    photo = _add(db, 1)
    with db.write() as conn:
        repo.insert_like(conn, photo.id, MEMBER, _stamp(2))
    with db.write() as conn:
        repo.delete_likes(conn, photo.id)
        assert repo.delete_photo(conn, photo.id) == 1
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM photo_likes").fetchone()[0] == 0


@pytest.mark.ac("AC-5", "BR-15")
def test_a_user_sees_only_photos_selected_to_them_newest_first(db: Database) -> None:
    _add(db, 1, selected=OTHER_MEMBER)
    older = _add(db, 2, selected=MEMBER)
    newer = _add(db, 3, selected=MEMBER)
    with db.read() as conn:
        views = repo.list_page(conn, MEMBER_CALLER, None, PAGE_SIZE + 1)
    assert [view.photo.id for view in views] == [newer.id, older.id]


@pytest.mark.ac("AC-4")
def test_an_admin_sees_only_photos_they_uploaded(db: Database) -> None:
    mine = _add(db, 1, uploader=ADMIN)
    _add(db, 2, uploader=OTHER_ADMIN)
    with db.read() as conn:
        views = repo.list_page(conn, ADMIN_CALLER, None, PAGE_SIZE + 1)
    assert [view.photo.id for view in views] == [mine.id]


@pytest.mark.ac("AC-15", "BR-15")
def test_cursor_continues_after_the_last_item_even_when_newer_photos_arrive(db: Database) -> None:
    first_batch = [_add(db, second) for second in range(1, 4)]
    with db.read() as conn:
        page = repo.list_page(conn, MEMBER_CALLER, None, 2)
    last = page[-1].photo
    _add(db, 30)
    with db.read() as conn:
        after = repo.list_page(conn, MEMBER_CALLER, Cursor(last.uploaded_at, last.id), 10)
    assert [view.photo.id for view in after] == [first_batch[0].id]


@pytest.mark.ac("AC-6", "AC-16")
def test_neighbours_are_taken_from_the_callers_order_and_never_wrap(db: Database) -> None:
    oldest = _add(db, 1)
    middle = _add(db, 2)
    newest = _add(db, 3)
    _add(db, 4, selected=OTHER_MEMBER)
    with db.read() as conn:
        assert repo.neighbour_newer(conn, MEMBER_CALLER, newest) is None
        assert repo.neighbour_older(conn, MEMBER_CALLER, oldest) is None
        before_middle = repo.neighbour_newer(conn, MEMBER_CALLER, middle)
        after_middle = repo.neighbour_older(conn, MEMBER_CALLER, middle)
    assert before_middle is not None and before_middle.photo.id == newest.id
    assert after_middle is not None and after_middle.photo.id == oldest.id


@pytest.mark.ac("AC-17")
def test_liked_photos_list_names_only_the_uploaders_photos(db: Database) -> None:
    mine = _add(db, 1, uploader=ADMIN, name="Mine")
    theirs = _add(db, 2, uploader=OTHER_ADMIN, name="Theirs")
    with db.write() as conn:
        repo.insert_like(conn, mine.id, MEMBER, _stamp(5))
        repo.insert_like(conn, theirs.id, MEMBER, _stamp(5))
    with db.read() as conn:
        rows = repo.liked_photos_page(conn, ADMIN, MEMBER, None, PAGE_SIZE + 1)
    assert [(row.photo_id, row.name) for row in rows] == [(mine.id, "Mine")]


@pytest.mark.ac("AC-19")
def test_storage_keys_of_all_rows_are_listed_for_the_orphan_sweep(db: Database) -> None:
    photo = _add(db, 1)
    with db.read() as conn:
        assert photo.storage_key in repo.all_storage_keys(conn)


@pytest.mark.ac("BR-5")
def test_photo_without_a_selected_user_is_visible_to_its_uploader_only(db: Database) -> None:
    photo = _add(db, 1, selected=None)
    with db.read() as conn:
        assert [v.photo.id for v in repo.list_page(conn, ADMIN_CALLER, None, 10)] == [photo.id]
        assert repo.list_page(conn, MEMBER_CALLER, None, 10) == []
