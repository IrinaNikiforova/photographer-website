"""Shared fixtures: settings with per-test storage, a fake clock, a fake user-service and a live HTTP server.

Every test gets its own SQLite file and photo directory under tmp_path, and its own fake user-service.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from app.config import Settings
from app.factory import build_runtime
from tests.fake_user_service import FakeAccount, FakeUserService
from tests.support import ApiClient, FakeClock, b64, new_clock, running_server, running_wsgi


@pytest.fixture
def clock() -> FakeClock:
    return new_clock()


@pytest.fixture
def user_service() -> Iterator[FakeUserService]:
    """A fake user-service on an ephemeral port. Released (so no handler stays blocked) before the server closes."""
    fake = FakeUserService()
    with running_wsgi(fake) as server:
        fake.port = int(server.effective_port)
        try:
            yield fake
        finally:
            fake.release.set()


@pytest.fixture
def settings(tmp_path: Path, user_service: FakeUserService) -> Settings:
    return Settings(
        db_path=tmp_path / "photo-service.sqlite3",
        storage_dir=tmp_path / "photos",
        host="127.0.0.1",
        port=0,
        user_service_base_url=user_service.base_url,
        user_service_connect_timeout_s=1.0,
        user_service_timeout_s=3.0,
        upload_workers=2,
        sqlite_busy_timeout_ms=5000,
        log_level="INFO",
    )


@pytest.fixture
def application(settings: Settings, clock: FakeClock) -> Iterator[Any]:
    runtime = build_runtime(settings, clock)
    try:
        yield runtime.app
    finally:
        runtime.workers.close()


@pytest.fixture
def api(application: Any) -> Iterator[ApiClient]:
    """A live server (Waitress, as in production) on an ephemeral port, serving the photo-service application."""
    with running_server(application) as server:
        yield ApiClient("127.0.0.1", int(server.effective_port))


@pytest.fixture
def admin(user_service: FakeUserService) -> FakeAccount:
    return user_service.add_account("ADMIN")


@pytest.fixture
def other_admin(user_service: FakeUserService) -> FakeAccount:
    return user_service.add_account("ADMIN")


@pytest.fixture
def member(user_service: FakeUserService) -> FakeAccount:
    return user_service.add_account("USER")


@pytest.fixture
def other_member(user_service: FakeUserService) -> FakeAccount:
    return user_service.add_account("USER")


@pytest.fixture
def make_photo(api: ApiClient, clock: FakeClock) -> Callable[..., dict[str, Any]]:
    """Uploads a photo as the given ADMIN and returns the 201 body. Advances the clock so that order is known."""

    def _make(
        admin_account: FakeAccount,
        content: bytes,
        *,
        name: str = "Beach",
        selected: FakeAccount | None = None,
    ) -> dict[str, Any]:
        clock.advance(1)
        body: dict[str, Any] = {"name": name, "contentBase64": b64(content)}
        if selected is not None:
            body["selectedUserId"] = selected.id
        response = api.post("/api/v1/photos", body=body, token=admin_account.token)
        assert response.status == 201, response.raw[:300]
        photo: dict[str, Any] = response.json
        return photo

    return _make
