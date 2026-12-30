"""Browser session of the web frontend (ADR-0014 decisions 4, 5 and 10).

The store is in process memory. It holds the API access token of each signed-in browser, keyed by a random session
identifier (256 bits). The identifier is the only value the browser receives (cookie gn_session). The token never
leaves this process and is never written to disk, a log, a page or a URL.

A browser with no record (anonymous) is identified by a random identifier that is not stored: the server does not
keep anything for anonymous visitors. Restarting the process removes every record, so every user is signed out.
"""

from __future__ import annotations

import logging
import re
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

logger = logging.getLogger("web.session")

SESSION_COOKIE: Final = "gn_session"
SESSION_ID_BYTES: Final = 32
SESSION_ID_PATTERN: Final = re.compile(r"[A-Za-z0-9_-]{43}")


@dataclass(frozen=True)
class SignedInSession:
    """One signed-in browser. expires_at is on the store's clock (seconds). role is the account role at sign-in."""

    access_token: str
    expires_at: float
    role: str


def new_session_id() -> str:
    """A new random identifier: 256 bits, URL-safe text."""
    return secrets.token_urlsafe(SESSION_ID_BYTES)


def is_well_formed_session_id(value: str | None) -> bool:
    return value is not None and SESSION_ID_PATTERN.fullmatch(value) is not None


class SessionStore:
    """Signed-in records, bounded in size. Expired records are removed when the store is used.

    Every operation holds one lock, so the store can be shared by the request threads of the server. The lock is
    held only for dictionary work; no API call is made while it is held.
    """

    def __init__(self, max_entries: int, clock: Callable[[], float]) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be at least 1")
        self._max_entries = max_entries
        self._clock = clock
        self._records: dict[str, SignedInSession] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired()
            return len(self._records)

    def get(self, session_id: str | None) -> SignedInSession | None:
        """The signed-in record for an identifier, or None when there is none or it has expired."""
        if session_id is None:
            return None
        with self._lock:
            record = self._records.get(session_id)
            if record is None:
                return None
            if self._clock() >= record.expires_at:
                self._records.pop(session_id, None)
                return None
            return record

    def start(self, access_token: str, expires_in: int, role: str) -> str:
        """Store a token and its role under a new identifier and return the identifier (rotation at login).

        When the store is full, the record that expires first is removed. This is logged without any identifier.
        """
        with self._lock:
            self._purge_expired()
            if len(self._records) >= self._max_entries:
                oldest = min(self._records, key=lambda key: self._records[key].expires_at)
                self._records.pop(oldest, None)
                logger.warning("session store full: the record that expires first was removed")
            session_id = new_session_id()
            self._records[session_id] = SignedInSession(
                access_token=access_token,
                expires_at=self._clock() + expires_in,
                role=role,
            )
            return session_id

    def remove(self, session_id: str | None) -> None:
        """Forget a record. Sign-out calls this and makes no call to any API (ADR-0014 decision 10)."""
        if session_id is not None:
            with self._lock:
                self._records.pop(session_id, None)

    def _purge_expired(self) -> None:
        """Remove expired records. The caller must hold the lock."""
        now = self._clock()
        expired = [key for key, record in self._records.items() if now >= record.expires_at]
        for key in expired:
            self._records.pop(key, None)
