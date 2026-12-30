"""Photo files on local disk (ADR-0008, decisions 1 and 2).

Files live in PHOTO_STORAGE_DIR under a random name (a UUID version 4 plus .jpg or .png). The client's name is never
used as a path. Nothing serves this directory; files are reached only through the API.
"""

from __future__ import annotations

import logging
import os
import re
import stat
from collections.abc import Collection
from pathlib import Path
from typing import Final

from app.media import ContentType
from app.util import new_id

logger = logging.getLogger("photo_service.storage")

STORAGE_NAME: Final = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\.(jpg|png)")
EXTENSIONS: Final = {ContentType.JPEG: ".jpg", ContentType.PNG: ".png"}
DIRECTORY_MODE: Final = 0o700
FILE_MODE: Final = 0o600
ORPHAN_MIN_AGE_S: Final = 15 * 60


class StorageError(RuntimeError):
    """The storage directory cannot be used (missing, not a directory, or not writable)."""


class PhotoFileStore:
    """Reads, writes and deletes photo files in one directory on local disk."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    @property
    def directory(self) -> Path:
        return self._directory

    def ensure_directory(self) -> None:
        """Create the directory with mode 0700 if missing. Raises StorageError if it is not usable."""
        try:
            self._directory.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"cannot create the photo storage directory: {exc.strerror}") from exc
        if not self._directory.is_dir() or not os.access(self._directory, os.W_OK | os.X_OK):
            raise StorageError("the photo storage directory is not writable")

    def write_new(self, content: bytes, content_type: ContentType) -> str:
        """Write content under a new random name, fsync it, and return the storage key."""
        key = f"{new_id()}{EXTENSIONS[content_type]}"
        path = self._path_for(key)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            self._remove(path)
            raise
        return key

    def read(self, key: str) -> bytes:
        return self._path_for(key).read_bytes()

    def delete(self, key: str) -> None:
        """Remove a file. A missing file is not an error. Other failures are logged; the orphan sweep backs this up."""
        self._remove(self._path_for(key))

    def sweep_orphans(self, referenced: Collection[str], now_s: float, min_age_s: float = ORPHAN_MIN_AGE_S) -> int:
        """Delete photo files that no row references and that are older than min_age_s. Returns the count removed."""
        removed = 0
        for entry in self._directory.iterdir():
            if STORAGE_NAME.fullmatch(entry.name) is None or entry.name in referenced:
                continue
            try:
                info = entry.stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or now_s - info.st_mtime < min_age_s:
                continue
            if self._remove(entry):
                removed += 1
        if removed:
            logger.info("Orphan sweep removed %d photo file(s)", removed)
        return removed

    def _path_for(self, key: str) -> Path:
        if STORAGE_NAME.fullmatch(key) is None:
            raise ValueError("invalid storage key")
        return self._directory / key

    @staticmethod
    def _remove(path: Path) -> bool:
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        except OSError as exc:
            logger.warning("Could not remove a photo file: %s", type(exc).__name__)
            return False
        return True
