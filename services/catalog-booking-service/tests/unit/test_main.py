"""Start-up path: main() reads the configuration, migrates, logs the listening address and closes the server.

The server is replaced by a stub that returns from run() at once, so no socket is opened and no process is killed.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest
from flask import Flask

from app import main as main_module


class _StubServer:
    effective_port = "8093"  # Waitress reports the bound port as text at run time

    def __init__(self) -> None:
        self.closed = False

    def run(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


def test_main_logs_the_listening_address_and_closes_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    stub = _StubServer()
    monkeypatch.setenv("CATALOG_BOOKING_DB_PATH", str(tmp_path / "main.sqlite3"))
    monkeypatch.setenv("PORT", "8093")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setattr(main_module, "create_application", lambda settings: Flask("stub"))
    monkeypatch.setattr(main_module, "create_http_server", lambda app, host, port: stub)

    with caplog.at_level(logging.INFO, logger="catalog_booking_service"):
        exit_code = main_module.main()

    assert exit_code == 0
    assert stub.closed
    messages = [record.getMessage() for record in caplog.records if record.name == "catalog_booking_service"]
    assert "listening on 127.0.0.1:8093" in messages


def test_invalid_configuration_exits_with_status_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "not-a-number")
    assert main_module.main() == 2


def test_start_up_failure_exits_with_status_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "file-not-dir"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("CATALOG_BOOKING_DB_PATH", str(blocker / "db.sqlite3"))

    def fail(settings: Any) -> Flask:
        raise OSError("cannot create directory")

    monkeypatch.setattr(main_module, "create_application", fail)
    assert main_module.main() == 1
