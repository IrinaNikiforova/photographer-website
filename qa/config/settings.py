"""Harness configuration, read from environment variables and an optional qa/.env file.

No pytest import and no side effects at import time. Secrets are read from the environment only and are never
printed or written to logs.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

QA_DIR: Path = Path(__file__).resolve().parents[1]
REPO_ROOT: Path = QA_DIR.parent

# The web site (services/web) is not started by the harness yet (ADR-0015 D1 to D3). UI tests use a running site.
# 8004 is the local default of web (ADR-0014 decision 14). Override with WEB_BASE_URL.
DEFAULT_WEB_BASE_URL: str = "http://127.0.0.1:8004"
# The user-service that the running web site calls. UI tests create their accounts here, so the web site can sign them
# in. Override with UI_USER_SERVICE_BASE_URL. This is not the managed service of the API tests.
DEFAULT_UI_USER_SERVICE_BASE_URL: str = "http://127.0.0.1:8001"


@dataclass(frozen=True)
class Settings:
    """Frozen harness settings. Managed mode starts the service; external mode uses a running service."""

    service_dir: Path
    service_python: Path
    external_base_url: str | None
    external_seed_password: str | None
    http_timeout_seconds: float
    ready_timeout_seconds: float
    stop_timeout_seconds: float
    docs_dir: Path
    results_dir: Path
    web_base_url: str
    ui_user_service_base_url: str

    @property
    def managed(self) -> bool:
        """True when the harness starts and owns the service process."""
        return self.external_base_url is None


def _positive_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number of seconds") from exc
    if value <= 0:
        raise ValueError(f"{name} must be greater than 0")
    return value


def _path(env: Mapping[str, str], name: str, default: Path) -> Path:
    raw = env.get(name, "").strip()
    return Path(raw).expanduser() if raw else default


def _url(env: Mapping[str, str], name: str, default: str) -> str:
    """A base URL without a trailing slash. Only the value is read; no secret is expected in a URL."""
    raw = env.get(name, "").strip().rstrip("/")
    return raw or default


def load_dotenv_file(path: Path, target: dict[str, str]) -> None:
    """Add KEY=VALUE pairs from a local .env file. Variables already set in the environment win."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        target.setdefault(key.strip(), value.strip().strip("\"'"))


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build settings. Pass a mapping in tests; the default reads os.environ and qa/.env."""
    if environ is None:
        env: dict[str, str] = dict(os.environ)
        load_dotenv_file(QA_DIR / ".env", env)
    else:
        env = dict(environ)

    service_dir = _path(env, "USER_SERVICE_DIR", REPO_ROOT / "services" / "user-service")
    default_python = service_dir / ".venv" / "bin" / "python"
    service_python = _path(env, "USER_SERVICE_PYTHON", default_python)

    base_url = env.get("USER_SERVICE_BASE_URL", "").strip().rstrip("/") or None
    seed_password = env.get("QA_SEED_ADMIN_PASSWORD", "") or None

    return Settings(
        service_dir=service_dir,
        service_python=service_python,
        external_base_url=base_url,
        external_seed_password=seed_password,
        http_timeout_seconds=_positive_float(env, "QA_HTTP_TIMEOUT_SECONDS", 10.0),
        ready_timeout_seconds=_positive_float(env, "QA_READY_TIMEOUT_SECONDS", 15.0),
        stop_timeout_seconds=_positive_float(env, "QA_STOP_TIMEOUT_SECONDS", 10.0),
        docs_dir=_path(env, "QA_DOCS_DIR", REPO_ROOT / "docs"),
        results_dir=_path(env, "QA_RESULTS_DIR", REPO_ROOT / "test-results" / "qa"),
        web_base_url=_url(env, "WEB_BASE_URL", DEFAULT_WEB_BASE_URL),
        ui_user_service_base_url=_url(env, "UI_USER_SERVICE_BASE_URL", DEFAULT_UI_USER_SERVICE_BASE_URL),
    )
