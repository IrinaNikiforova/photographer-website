"""Per-application and per-request state shared by the page blueprints.

- AppContext holds the settings, the session store and the API clients of one application.
- The request helpers read the browser identifier, create one for a form, rotate it at login and apply cookies
  when the response is built (in app/factory.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from flask import Flask, current_app, g, request

from app.backends import CatalogApi, PhotoApi, UserApi
from app.browser_session import (
    SESSION_COOKIE,
    SessionStore,
    SignedInSession,
    is_well_formed_session_id,
    new_session_id,
)
from app.config import Settings
from app.security import csrf_token, csrf_token_matches, origin_matches

EXTENSION_KEY: Final = "gn_web"
PENDING_SESSION_KEY: Final = "pending_session_id"
PENDING_LANGUAGE_KEY: Final = "pending_language"
MAX_CURSOR_LENGTH: Final = 200


@dataclass(frozen=True)
class AppContext:
    settings: Settings
    sessions: SessionStore
    users: UserApi
    photos: PhotoApi
    catalog: CatalogApi


def attach_context(app: Flask, context: AppContext) -> None:
    app.extensions[EXTENSION_KEY] = context


def context() -> AppContext:
    value: AppContext = current_app.extensions[EXTENSION_KEY]
    return value


def request_session_id() -> str | None:
    """The identifier the browser sent in its cookie, when well formed. Used to check forms."""
    value = request.cookies.get(SESSION_COOKIE)
    return value if is_well_formed_session_id(value) else None


def effective_session_id() -> str | None:
    """The identifier for this request: a rotated one set earlier in the request, else the cookie."""
    pending: str | None = g.get(PENDING_SESSION_KEY)
    return pending if pending is not None else request_session_id()


def ensure_session_id() -> str:
    """The identifier for this browser, created (and set as a cookie) when there is none yet."""
    current = effective_session_id()
    if current is not None:
        return current
    created = new_session_id()
    g.pending_session_id = created
    return created


def current_record() -> SignedInSession | None:
    """The signed-in record of this browser, or None. Looks only at local state (no API call)."""
    return context().sessions.get(effective_session_id())


def start_signed_in(access_token: str, expires_in: int, role: str) -> None:
    """Store a token and the account role after sign-in. The identifier is rotated: the old one is dropped."""
    store = context().sessions
    store.remove(request_session_id())
    g.pending_session_id = store.start(access_token, expires_in, role)


def end_session() -> None:
    """Local sign-out: forget the record of this browser. No API call (ADR-0014 decision 10)."""
    store = context().sessions
    store.remove(effective_session_id())
    g.pending_session_id = None


def cursor_argument() -> str | None:
    """The paging cursor from the query string. A missing or over-long value (contract maxLength 200) means page one."""
    value = request.args.get("cursor")
    if not value or len(value) > MAX_CURSOR_LENGTH:
        return None
    return value


def csrf_for_forms() -> str:
    """The CSRF token to put in a form of this page."""
    return csrf_token(context().settings.secret_key, ensure_session_id())


def form_is_trusted() -> bool:
    """A state-changing form is accepted only with a matching Origin (or Referer) and CSRF token."""
    origin_ok = origin_matches(
        request.headers.get("Origin"),
        request.headers.get("Referer"),
        request.scheme,
        request.host,
    )
    if not origin_ok:
        return False
    return csrf_token_matches(
        context().settings.secret_key,
        request_session_id(),
        request.form.get("csrf_token"),
    )
