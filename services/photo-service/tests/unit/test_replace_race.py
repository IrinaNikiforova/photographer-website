"""Two replacements of one photo (REQ-002 BR-24, AC-20; ADR-0008 decision 2).

The interleaving is made deterministic: a second replace commits between the first replace's ownership read and its
write of the new file. The first replace must then remove the file the row referenced when it committed (the second
replace's file), and leave exactly one live file: its own.

The same rule covers a delete that loses a race with a replace (no orphan file), and a content read whose file was
removed between the row read and the file read (the row is read once more, and the answer follows the new state).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from app.auth import Caller, Role
from app.db import Database
from app.errors import ApiError
from app.media import ContentType
from app.service import PhotoService
from app.storage import PhotoFileStore
from app.userclient import UserServiceClient
from app.util import utc_now
from app.workers import BoundedWorkers
from tests.images import build_jpeg, build_png
from tests.support import b64, photo_row, stored_files


class _InterleavingStore(PhotoFileStore):
    """Runs one hook just before its next write of a new file, so that another replace can commit in between."""

    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.hook: Callable[[], None] | None = None

    def write_new(self, content: bytes, content_type: ContentType) -> str:
        hook, self.hook = self.hook, None
        if hook is not None:
            hook()
        return super().write_new(content, content_type)


def _body(content: bytes, name: str | None = None) -> bytes:
    payload: dict[str, str] = {"contentBase64": b64(content)}
    if name is not None:
        payload["name"] = name
    return json.dumps(payload).encode("utf-8")


@pytest.fixture
def service(tmp_path: Path) -> Iterator[tuple[PhotoService, _InterleavingStore, Database]]:
    db = Database(tmp_path / "photo-service.sqlite3", busy_timeout_ms=5000)
    db.initialise()
    store = _InterleavingStore(tmp_path / "photos")
    store.ensure_directory()
    workers = BoundedWorkers(2)
    users = UserServiceClient("http://127.0.0.1:9", 1.0, 3.0)
    try:
        yield PhotoService(db=db, store=store, workers=workers, users=users, clock=utc_now), store, db
    finally:
        workers.close()


@pytest.mark.ac("BR-24", "AC-20")
def test_replace_that_loses_the_race_removes_the_file_the_row_referenced_and_keeps_one_live_file(
    service: tuple[PhotoService, _InterleavingStore, Database], tmp_path: Path
) -> None:
    photo_service, store, db = service
    admin = Caller(id=str(uuid.uuid4()), role=Role.ADMIN)
    created = photo_service.upload(admin, None, lambda: _body(build_jpeg(), name="Race"))
    photo_id = str(created["id"])
    original_key = photo_row(db.path, photo_id)["storage_key"]

    def committed_first() -> None:
        photo_service.replace_file(admin, photo_id, lambda: _body(build_png()))

    store.hook = committed_first
    final = photo_service.replace_file(admin, photo_id, lambda: _body(build_jpeg()))

    live_key = photo_row(db.path, photo_id)["storage_key"]
    assert final["contentType"] == "image/jpeg"
    assert stored_files(tmp_path / "photos") == {live_key}
    assert original_key not in stored_files(tmp_path / "photos")


@pytest.mark.ac("BR-23", "BR-24", "AC-19")
def test_delete_that_loses_the_race_removes_the_file_the_replace_made_live_and_leaves_no_orphan(
    service: tuple[PhotoService, _InterleavingStore, Database], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A replace commits after the delete's ownership read and before the delete's write transaction.

    The delete must read the storage key inside its write transaction, so it removes the file the replace made live.
    With the key read before the transaction, that file would stay in the storage directory as an orphan.
    """
    photo_service, _store, db = service
    admin = Caller(id=str(uuid.uuid4()), role=Role.ADMIN)
    created = photo_service.upload(admin, None, lambda: _body(build_jpeg(), name="Race"))
    photo_id = str(created["id"])
    original_key = photo_row(db.path, photo_id)["storage_key"]

    original_read = db.read
    pending: list[Callable[[], None]] = []

    @contextmanager
    def read_then_run_pending() -> Iterator[object]:
        with original_read() as conn:
            yield conn
        if pending:
            pending.pop()()

    def replace_committed_before_the_write() -> None:
        photo_service.replace_file(admin, photo_id, lambda: _body(build_png()))
        replaced = photo_row(db.path, photo_id)
        assert replaced is not None
        assert replaced["storage_key"] != original_key

    monkeypatch.setattr(db, "read", read_then_run_pending)
    pending.append(replace_committed_before_the_write)

    assert photo_service.delete(admin, photo_id) == photo_id

    assert photo_row(db.path, photo_id) is None
    assert stored_files(tmp_path / "photos") == set()


@pytest.mark.ac("AC-20", "BR-24")
def test_content_read_that_finds_the_file_replaced_answers_with_the_new_content(
    service: tuple[PhotoService, _InterleavingStore, Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first file read misses after a replace; the re-read must find the new file."""
    photo_service, store, _db = service
    admin = Caller(id=str(uuid.uuid4()), role=Role.ADMIN)
    created = photo_service.upload(admin, None, lambda: _body(build_jpeg(), name="Reread"))
    photo_id = str(created["id"])
    new_content = build_png()
    original_read = store.read
    reads: list[str] = []

    def read_missing_once_after_a_replace(key: str) -> bytes:
        if not reads:
            reads.append(key)
            photo_service.replace_file(admin, photo_id, lambda: _body(new_content))
            raise FileNotFoundError(key)
        reads.append(key)
        return original_read(key)

    monkeypatch.setattr(store, "read", read_missing_once_after_a_replace)

    result = photo_service.get_content(admin, photo_id)

    assert result == {"contentBase64": b64(new_content), "contentType": "image/png"}
    assert len(reads) == 2
    assert reads[0] != reads[1]


@pytest.mark.ac("AC-19", "AC-7")
def test_content_read_that_finds_the_photo_deleted_answers_404_for_an_admin(
    service: tuple[PhotoService, _InterleavingStore, Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The row is read, a delete removes the photo and its file, the first file read misses, and the re-read is 404."""
    photo_service, store, _db = service
    admin = Caller(id=str(uuid.uuid4()), role=Role.ADMIN)
    created = photo_service.upload(admin, None, lambda: _body(build_jpeg(), name="Gone"))
    photo_id = str(created["id"])
    reads: list[str] = []

    def read_missing_once_after_a_delete(key: str) -> bytes:
        if not reads:
            reads.append(key)
            photo_service.delete(admin, photo_id)
            raise FileNotFoundError(key)
        raise AssertionError("the re-read must not reach the file store once the photo is gone")

    monkeypatch.setattr(store, "read", read_missing_once_after_a_delete)

    with pytest.raises(ApiError) as caught:
        photo_service.get_content(admin, photo_id)

    assert caught.value.status == 404
    assert caught.value.code == "PHOTO_NOT_FOUND"
    assert len(reads) == 1
