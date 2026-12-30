"""Unit tests for photo files on disk and the orphan sweep (ADR-0008, decision 1 and 2)."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from app.media import ContentType
from app.storage import ORPHAN_MIN_AGE_S, PhotoFileStore, StorageError

NOW = 1_800_000_000.0


def test_write_new_stores_content_under_a_random_name_with_owner_only_mode(tmp_path: Path) -> None:
    store = PhotoFileStore(tmp_path / "photos")
    store.ensure_directory()
    first = store.write_new(b"jpeg-bytes", ContentType.JPEG)
    second = store.write_new(b"png-bytes", ContentType.PNG)
    assert first != second
    assert first.endswith(".jpg") and second.endswith(".png")
    assert store.read(first) == b"jpeg-bytes"
    mode = stat.S_IMODE(os.stat(store.directory / first).st_mode)
    assert mode == 0o600


def test_storage_directory_is_created_with_mode_0700(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "photos"
    PhotoFileStore(target).ensure_directory()
    assert target.is_dir()
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o700


def test_a_path_that_is_a_file_is_not_a_usable_storage_directory(tmp_path: Path) -> None:
    blocker = tmp_path / "photos"
    blocker.write_text("not a directory", encoding="utf-8")
    with pytest.raises(StorageError):
        PhotoFileStore(blocker).ensure_directory()


def test_delete_removes_the_file_and_a_missing_file_is_not_an_error(tmp_path: Path) -> None:
    store = PhotoFileStore(tmp_path)
    key = store.write_new(b"data", ContentType.JPEG)
    store.delete(key)
    assert not (tmp_path / key).exists()
    store.delete(key)


@pytest.mark.parametrize("key", ["../../etc/passwd", "photo.jpg", "00000000-0000-4000-8000-000000000000.gif"])
def test_keys_that_are_not_generated_names_are_rejected(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="invalid storage key"):
        PhotoFileStore(tmp_path).read(key)


def test_orphan_sweep_removes_only_old_unreferenced_photo_files(tmp_path: Path) -> None:
    store = PhotoFileStore(tmp_path)
    kept = store.write_new(b"referenced", ContentType.JPEG)
    young = store.write_new(b"young", ContentType.PNG)
    old = store.write_new(b"old", ContentType.JPEG)
    foreign = tmp_path / "notes.txt"
    foreign.write_text("not a photo", encoding="utf-8")
    for name in (kept, young, old, "notes.txt"):
        os.utime(tmp_path / name, (NOW - ORPHAN_MIN_AGE_S - 60, NOW - ORPHAN_MIN_AGE_S - 60))
    os.utime(tmp_path / young, (NOW - 10, NOW - 10))

    removed = store.sweep_orphans(referenced={kept}, now_s=NOW)

    assert removed == 1
    assert (tmp_path / kept).exists()
    assert (tmp_path / young).exists()
    assert not (tmp_path / old).exists()
    assert foreign.exists()
