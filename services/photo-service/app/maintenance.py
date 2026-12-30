"""Crash recovery for photo files (ADR-0008, decision 2): the orphan sweep at start-up and every hour.

A crash between the file write and the commit leaves a file that no row references. Such a file is deleted once it is
older than 15 minutes, so a write that is still in progress is never removed.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Final

from app import repository as repo
from app.db import Database
from app.storage import PhotoFileStore

logger = logging.getLogger("photo_service.maintenance")
SWEEP_INTERVAL_S: Final = 3600.0


def sweep_orphans(db: Database, store: PhotoFileStore, now_s: float) -> int:
    """Remove unreferenced photo files older than 15 minutes. Returns the number removed."""
    with db.read() as conn:
        referenced = repo.all_storage_keys(conn)
    return store.sweep_orphans(referenced, now_s)


class OrphanSweeper:
    """Runs sweep_orphans every interval on a daemon thread until stop() is called."""

    def __init__(self, db: Database, store: PhotoFileStore, interval_s: float = SWEEP_INTERVAL_S) -> None:
        self._db = db
        self._store = store
        self._interval_s = interval_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="photo-orphan-sweep", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.wait(self._interval_s):
            try:
                sweep_orphans(self._db, self._store, time.time())
            except Exception as exc:
                logger.error("Orphan sweep failed: %s", type(exc).__name__, exc_info=exc)
