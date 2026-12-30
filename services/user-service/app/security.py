"""Password hashing (ADR-0004) and opaque bearer tokens (ADR-0003)."""

from __future__ import annotations

import hashlib
import secrets
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

TOKEN_BYTES = 32  # 256 bits of randomness


def generate_token() -> str:
    """Return a new opaque bearer token: 256 random bits, URL-safe text."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Return the value stored in auth_tokens.token_hash (SHA-256, hex). The token itself is never stored."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class PasswordHashingService:
    """Argon2id hashing with a bounded number of concurrent operations.

    Hashing uses about 19 MiB per call, so concurrency is capped by HASH_WORKERS (ADR-0004).
    Callers must invoke these methods outside database transactions.
    """

    def __init__(
        self,
        *,
        memory_kib: int,
        time_cost: int,
        parallelism: int,
        workers: int,
    ) -> None:
        self._hasher = PasswordHasher(
            time_cost=time_cost,
            memory_cost=memory_kib,
            parallelism=parallelism,
            hash_len=32,
            salt_len=16,
        )
        self._slots = threading.BoundedSemaphore(workers)
        # Fixed dummy hash for unknown emails, so login takes similar time (ADR-0004).
        self._dummy_hash = self._hasher.hash(generate_token())

    @contextmanager
    def _slot(self) -> Iterator[None]:
        self._slots.acquire()
        try:
            yield
        finally:
            self._slots.release()

    def hash_password(self, password: str) -> str:
        with self._slot():
            return self._hasher.hash(password)

    def verify(self, stored_hash: str, password: str) -> bool:
        """Return True when the password matches. Unexpected errors (corrupt hash) propagate."""
        with self._slot():
            try:
                return self._hasher.verify(stored_hash, password)
            except VerifyMismatchError:
                return False

    def verify_unknown_user(self, password: str) -> None:
        """Run one verification against the dummy hash and discard the result (timing equalisation)."""
        self.verify(self._dummy_hash, password)

    def needs_rehash(self, stored_hash: str) -> bool:
        return self._hasher.check_needs_rehash(stored_hash)
