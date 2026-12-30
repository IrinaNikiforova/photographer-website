"""Fixtures for the UI tests (ADR-0015 D5, ADR-0006 decision 10).

Nothing here starts a service. The web site (WEB_BASE_URL, default http://127.0.0.1:8004) and the user-service it calls
(UI_USER_SERVICE_BASE_URL, default http://127.0.0.1:8001) must already be running. The managed mode of the API suite
does not start the web site yet (ADR-0015 D1 to D3 are not implemented).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from playwright.sync_api import APIRequestContext, Playwright

from clients.api import ApiClient, HarnessError
from config.settings import Settings
from data.ui_accounts import Account, create_account


@pytest.fixture(scope="session", autouse=True)
def ui_services_ready(playwright: Playwright, settings: Settings) -> None:
    """Fail the UI run at once, with a clear message, when the web site or its user-service is not answering."""
    context: APIRequestContext = playwright.request.new_context()
    try:
        for name, base_url in (
            ("web site", settings.web_base_url),
            ("user-service", settings.ui_user_service_base_url),
        ):
            result = ApiClient(context, base_url, settings.http_timeout_seconds).send("GET", "/api/v1/health")
            if result.status != 200:
                raise HarnessError(f"the {name} at {base_url} is not ready (HTTP {result.status})")
    finally:
        context.dispose()


@pytest.fixture
def browser_context_args(browser_context_args: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Relative paths open on the web site. A new browser context has no cookies, so no visitor is signed in."""
    return {**browser_context_args, "base_url": settings.web_base_url}


@pytest.fixture
def ui_api(playwright: Playwright, settings: Settings) -> Iterator[ApiClient]:
    """API client for the user-service the web site uses. Used to create accounts and to check them."""
    context: APIRequestContext = playwright.request.new_context()
    try:
        yield ApiClient(context, settings.ui_user_service_base_url, settings.http_timeout_seconds)
    finally:
        context.dispose()


@pytest.fixture
def make_account(ui_api: ApiClient) -> Callable[[str], Account]:
    """Creates a USER account (ACTIVE, role USER) through the API. Each call makes a new account."""

    def _make(prefix: str = "ui.user") -> Account:
        return create_account(ui_api, prefix)

    return _make
