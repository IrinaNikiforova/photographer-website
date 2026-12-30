"""Bounded worker pool for upload and replacement work (ADR-0008, decision 6; ADR-0004 pattern).

Decoding, metadata removal and file writes run here, so that at most PHOTO_UPLOAD_WORKERS uploads use CPU and memory at
the same time. The request thread waits for the result with a deadline; a result that does not arrive is a 503.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Final

from app.errors import service_unavailable

WORKER_WAIT_S: Final = 30.0


class BoundedWorkers:
    def __init__(self, workers: int, wait_s: float = WORKER_WAIT_S) -> None:
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="photo-worker")
        self._wait_s = wait_s

    def run[T](self, function: Callable[..., T], *args: object) -> T:
        """Run function in the pool and return its result. Exceptions, including ApiError, are re-raised here."""
        future = self._executor.submit(function, *args)
        try:
            return future.result(timeout=self._wait_s)
        except FutureTimeoutError:
            future.cancel()
            raise service_unavailable() from None

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
