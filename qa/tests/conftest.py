"""Fixtures for the API tests (ADR-0006, companion page section 3.5).

Managed mode (default): one service process per pytest worker, with its own SQLite file, free port and seed password.
The run directory is removed when the session passes, and kept under test-results/ when it fails, when the session is
interrupted, or when the service did not exit cleanly.
External mode (USER_SERVICE_BASE_URL set): the given service is used, and the seed password comes from
QA_SEED_ADMIN_PASSWORD. Tests that need a managed service are not part of this step.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from types import FrameType

import pytest
from playwright.sync_api import APIRequestContext, Playwright

from clients.api import ApiClient, HarnessError
from clients.health import get_health
from clients.sessions import login
from config.settings import Settings, load_settings
from data.expected import HEALTH_OK, LOGIN_OK
from data.factories import Member, create_member
from data.identities import RUN_ID, SEED_ADMIN_EMAIL, generate_seed_password
from support.ports import free_loopback_port
from support.service_process import ServiceProcess, ServiceStopError, build_child_env, run_dir_for, worker_name


class ServiceInfo:
    """The service under test: its base URL and the seed admin password for this run."""

    def __init__(self, base_url: str, seed_password: str) -> None:
        self.base_url = base_url
        self._seed_password = seed_password

    @property
    def seed_password(self) -> str:
        return self._seed_password

    def __repr__(self) -> str:
        return f"ServiceInfo(base_url={self.base_url})"


@pytest.fixture(scope="session")
def settings() -> Settings:
    return load_settings()


@pytest.fixture(scope="session")
def session_api(playwright: Playwright, service: ServiceInfo, settings: Settings) -> Iterator[ApiClient]:
    """An API client for session-scoped setup (the seed admin token). Its own request context."""
    context: APIRequestContext = playwright.request.new_context()
    try:
        yield ApiClient(context, service.base_url, settings.http_timeout_seconds)
    finally:
        context.dispose()


@pytest.fixture(scope="session")
def service(request: pytest.FixtureRequest, playwright: Playwright, settings: Settings) -> Iterator[ServiceInfo]:
    """The service under test for this worker. Started in managed mode, or taken from the external URL."""
    if not settings.managed:
        if not settings.external_seed_password:
            raise HarnessError("external mode needs QA_SEED_ADMIN_PASSWORD for the seed admin account")
        assert settings.external_base_url is not None
        yield ServiceInfo(settings.external_base_url, settings.external_seed_password)
        return

    run_dir = run_dir_for(settings.results_dir, RUN_ID, worker_name())
    if run_dir.exists():
        raise HarnessError(f"run directory already exists: {run_dir}")
    seed_password = generate_seed_password()
    port = free_loopback_port()
    base_url = f"http://127.0.0.1:{port}"
    env = build_child_env(
        port=port,
        db_path=run_dir / "user-service.sqlite3",
        seed_password=seed_password,
        parent=dict(os.environ),
    )
    process = ServiceProcess(
        python=settings.service_python,
        service_dir=settings.service_dir,
        run_dir=run_dir,
        env=env,
    )
    with _sigterm_as_interrupt():
        try:
            # Any failure from here on (start, readiness, an interrupt) kills the child before the error propagates.
            process.start()
            # The request context is created only after start() has succeeded, so a failed start leaves none behind.
            context = playwright.request.new_context()
            try:
                probe_api = ApiClient(context, base_url, settings.http_timeout_seconds)
                process.wait_ready(lambda: _is_ready(probe_api), settings.ready_timeout_seconds)
            finally:
                context.dispose()
        except BaseException:
            process.kill()
            raise
        try:
            yield ServiceInfo(base_url, seed_password)
        finally:
            _stop_service(request, process, run_dir, settings.stop_timeout_seconds)


def _is_ready(probe_api: ApiClient) -> bool:
    try:
        return get_health(probe_api).status == HEALTH_OK.status
    except HarnessError:
        return False


# Set by pytest_keyboard_interrupt when the session is interrupted (Ctrl-C, or SIGTERM converted to KeyboardInterrupt).
_session_interrupted = False


def pytest_keyboard_interrupt(excinfo: pytest.ExceptionInfo[BaseException]) -> None:
    """pytest calls this before fixture teardown runs, so an interrupted session is known when the service stops.
    A KeyboardInterrupt raised inside a test body does not reach the fixture generator, so the flag is needed."""
    global _session_interrupted
    _session_interrupted = True


def _stop_service(request: pytest.FixtureRequest, process: ServiceProcess, run_dir: Path, timeout: float) -> None:
    """Stop the service and report its exit status and run directory. The run directory is removed only when the
    session passed and was not interrupted, the service stopped with exit code 0, and it did not exit early."""
    exit_code: int | None = None
    killed_after_deadline = False
    try:
        exit_code = process.stop(timeout)
    except ServiceStopError:
        killed_after_deadline = True
        raise
    finally:
        exited_early = process.exited_before_stop is True
        # exit_code is None when stop() raised: the exit code is then unknown, and the run directory is kept.
        keep = request.session.testsfailed > 0 or _session_interrupted or exited_early or exit_code != 0
        if killed_after_deadline:
            _report(request, "service killed after the stop deadline")
        elif exit_code is None:
            _report(request, "service stop was interrupted before its exit code was known")
        elif exited_early:
            _report(request, f"service process had already exited (code {exit_code}) before stop was requested")
        else:
            _report(request, f"service stopped on SIGINT with code {exit_code}")
        _report(request, f"service run directory ({'kept' if keep else 'removed'}): {run_dir}")
        if not keep:
            shutil.rmtree(run_dir, ignore_errors=True)
    if exited_early:
        raise HarnessError(
            f"service exited with code {exit_code} during the session, before stop was requested; "
            f"log: {process.log_path}"
        )
    if exit_code != 0:
        raise HarnessError(f"service exited with code {exit_code} on SIGINT (expected 0); log: {process.log_path}")


def _report(request: pytest.FixtureRequest, message: str) -> None:
    """Write a line to the terminal. Session teardown output is captured by pytest, so print() would be lost."""
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is None:
        print(message, file=sys.stderr)
        return
    reporter.write_line(message)


@contextlib.contextmanager
def _sigterm_as_interrupt() -> Iterator[None]:
    """Turn SIGTERM into KeyboardInterrupt while the service runs, so pytest runs fixture teardown and the service is
    stopped. Without this, SIGTERM ends pytest at once and the child is left running. Main thread only.
    SIGKILL cannot be handled in-process; see qa/README.md."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def _raise_interrupt(signum: int, frame: FrameType | None) -> None:
        raise KeyboardInterrupt(f"terminated by signal {signum}")

    previous = signal.signal(signal.SIGTERM, _raise_interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


@pytest.fixture
def api(playwright: Playwright, service: ServiceInfo, settings: Settings) -> Iterator[ApiClient]:
    """An API client bound to the service. Each test gets its own Playwright request context, disposed at teardown."""
    context: APIRequestContext = playwright.request.new_context()
    try:
        yield ApiClient(context, service.base_url, settings.http_timeout_seconds)
    finally:
        context.dispose()


@pytest.fixture(scope="session")
def seed_admin_token(session_api: ApiClient, service: ServiceInfo) -> str:
    """A token for the seed admin. Read-only use: no test changes or locks the seed account."""
    result = login(session_api, SEED_ADMIN_EMAIL, service.seed_password)
    if result.status != LOGIN_OK.status:
        raise HarnessError(f"seed admin login failed: HTTP {result.status}")
    token: str = result.json()["accessToken"]
    return token


@pytest.fixture
def make_member(api: ApiClient) -> Callable[..., Member]:
    """Creates a USER with a unique email through self-registration and logs in. Use one per account needed."""

    def _make(prefix: str = "user.a", password: str | None = None) -> Member:
        if password is None:
            return create_member(api, prefix=prefix)
        return create_member(api, prefix=prefix, password=password)

    return _make
