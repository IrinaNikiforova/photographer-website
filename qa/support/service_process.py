"""Starts, probes and stops one managed user-service process (ADR-0006, decision 3; companion page, section 4).

The child environment is an allowlist plus the harness variables. It is never copied from the developer's shell.
The module contains no business assertions. Logs go to files in the run directory and are never echoed with secrets.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO

from clients.api import HarnessError

# Inherited from the developer's environment. Everything else is set by the harness.
INHERITED_ENV: tuple[str, ...] = ("PATH", "LANG", "LC_ALL", "TMPDIR")
# The child's PID is written here, in the run directory, so an operator can find it after an uncontrolled exit.
PID_FILE_NAME = "service.pid"
_POLL_INTERVAL_SECONDS = 0.1
_LOG_TAIL_LINES = 40


class ServiceStartError(HarnessError):
    """The service did not become ready. The message contains the exit code or the log tail."""


class ServiceStopError(HarnessError):
    """The service did not stop within the deadline and was killed."""


def build_child_env(
    *,
    port: int,
    db_path: Path,
    seed_password: str,
    parent: dict[str, str],
) -> dict[str, str]:
    """The environment of the service process. APP_ENV is not set, so the production path runs."""
    env = {name: parent[name] for name in INHERITED_ENV if name in parent}
    env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": str(port),
            "USER_SERVICE_DB_PATH": str(db_path),
            "SEED_ADMIN_PASSWORD": seed_password,
            # Hashing cost lowered for speed only. The service suite checks the defaults.
            "ARGON2_MEMORY_KIB": "8192",
            "ARGON2_TIME_COST": "1",
            "ARGON2_PARALLELISM": "1",
            "HASH_WORKERS": "2",
            "SQLITE_BUSY_TIMEOUT_MS": "5000",
            "AUTH_TOKEN_TTL_SECONDS": "28800",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


def _restore_sigint() -> None:
    """Runs in the child before exec. A parent that ignores SIGINT (for example a background job) would otherwise
    pass SIG_IGN on, and the service could not be stopped with SIGINT. Restoring Python's handler fixes that."""
    signal.signal(signal.SIGINT, signal.default_int_handler)


class ServiceProcess:
    """One service process with its own log files in run_dir."""

    def __init__(
        self,
        *,
        python: Path,
        service_dir: Path,
        run_dir: Path,
        env: dict[str, str],
    ) -> None:
        self._python = python
        self._service_dir = service_dir
        self._run_dir = run_dir
        self._env = env
        self._log_path = run_dir / "service.log"
        self._log_handle: IO[bytes] | None = None
        self._proc: subprocess.Popen[bytes] | None = None
        self._exited_before_stop: bool | None = None

    @property
    def log_path(self) -> Path:
        return self._log_path

    @property
    def exited_before_stop(self) -> bool | None:
        """None until stop() runs. True when the process had already exited before stop() was called."""
        return self._exited_before_stop

    def start(self) -> None:
        """Start `<python> -m app` in the service directory. Stdout and stderr go to the log file.

        The child leads its own session and process group, so signals sent to the group do not reach pytest's
        group, and a terminal Ctrl-C does not reach the service directly. stop() and kill() act on that group.
        """
        if not (self._service_dir / "app" / "__main__.py").is_file():
            raise ServiceStartError(f"service entry point not found under {self._service_dir}")
        if not self._python.exists():
            raise ServiceStartError(f"service interpreter not found: {self._python}")
        self._run_dir.mkdir(parents=True, exist_ok=True)
        self._log_handle = self._log_path.open("wb")
        self._proc = subprocess.Popen(
            [str(self._python), "-m", "app"],
            cwd=self._service_dir,
            env=self._env,
            stdin=subprocess.DEVNULL,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            preexec_fn=_restore_sigint,
            start_new_session=True,
        )
        (self._run_dir / PID_FILE_NAME).write_text(f"{self._proc.pid}\n", encoding="ascii")

    def wait_ready(self, probe: Callable[[], bool], timeout_seconds: float) -> None:
        """Call probe until it returns True. Fail at once if the process exits first, or at the deadline."""
        proc = self._require_started()
        deadline = time.monotonic() + timeout_seconds
        while True:
            exit_code = proc.poll()
            if exit_code is not None:
                raise ServiceStartError(f"service exited with code {exit_code} before it was ready\n{self.log_tail()}")
            if probe():
                return
            if time.monotonic() >= deadline:
                self.kill()
                raise ServiceStartError(f"service not ready within {timeout_seconds:g} s\n{self.log_tail()}")
            # Waits on the process handle with a short timeout. This is a poll, not a sleep.
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(timeout=_POLL_INTERVAL_SECONDS)

    def stop(self, timeout_seconds: float) -> int:
        """Send SIGINT to the service group (a normal stop, exit code 0), wait, and kill the group at the deadline.
        Any interruption during the wait also kills the group, then re-raises."""
        proc = self._require_started()
        try:
            self._exited_before_stop = proc.poll() is not None
            if not self._exited_before_stop:
                self._signal_group(signal.SIGINT)
            try:
                return proc.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired as exc:
                self._signal_group(signal.SIGKILL)
                proc.wait()
                raise ServiceStopError(f"service did not stop within {timeout_seconds:g} s and was killed") from exc
            except BaseException:
                # Any interruption (Ctrl-C, SIGTERM converted to KeyboardInterrupt, ...) while waiting: do not leave
                # the group running. The exit code is then unknown to the caller.
                self._signal_group(signal.SIGKILL)
                proc.wait()
                raise
        finally:
            self._close_log()

    def kill(self) -> None:
        """Kill the service group if the process is still running. Safe to call after a failed start."""
        if self._proc is not None and self._proc.poll() is None:
            self._signal_group(signal.SIGKILL)
            self._proc.wait()
        self._close_log()

    def _signal_group(self, sig: int) -> None:
        """Send sig to the process group that start() created. Only called while the child is not yet reaped,
        so the group ID cannot belong to another process."""
        if self._proc is None:
            return
        with contextlib.suppress(ProcessLookupError):  # The group has already gone.
            os.killpg(self._proc.pid, sig)

    def log_tail(self) -> str:
        if not self._log_path.exists():
            return "(no service log)"
        with self._log_path.open("rb") as handle:
            lines = handle.read().decode("utf-8", errors="replace").splitlines()
        return "\n".join(lines[-_LOG_TAIL_LINES:])

    def _require_started(self) -> subprocess.Popen[bytes]:
        if self._proc is None:
            raise ServiceStartError("service process was not started")
        return self._proc

    def _close_log(self) -> None:
        if self._log_handle is not None:
            self._log_handle.close()
            self._log_handle = None


def run_dir_for(results_dir: Path, run_id: str, worker: str) -> Path:
    """The run directory of one worker. Kept on failure, removed on success."""
    return results_dir / f"run-{run_id}-{worker}"


def worker_name() -> str:
    """The pytest-xdist worker name, or "main" when running without xdist."""
    return os.environ.get("PYTEST_XDIST_WORKER", "main")
