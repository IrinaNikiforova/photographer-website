"""Builds the Flask application: routes, hooks, cookies, headers, error pages and the API clients.

create_app takes an explicit transport and clock so that tests can run without a network and without sleeps.
Production uses the defaults (http.client transport, time.monotonic clock).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Final

from flask import Flask, Response, g, jsonify, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed

from app import client as client_views
from app import pages
from app.backends import CatalogApi, PhotoApi, UserApi
from app.browser_session import SESSION_COOKIE, SessionStore
from app.config import Settings
from app.i18n import translate
from app.language import (
    LANGUAGE_COOKIE,
    LANGUAGE_COOKIE_MAX_AGE_SECONDS,
    language_from_cookie,
    language_from_path,
    language_prefix,
)
from app.request_context import request_id_for, set_current_request_id
from app.responses import message_page
from app.routing import LanguageConverter
from app.security import apply_security_headers
from app.upstream import HttpClientTransport, Transport, UpstreamClient
from app.web_state import (
    PENDING_LANGUAGE_KEY,
    PENDING_SESSION_KEY,
    AppContext,
    attach_context,
    context,
    csrf_for_forms,
    current_record,
)

logger = logging.getLogger("web.http")
API_PREFIX: Final = "/api/"
MAX_FORM_BYTES: Final = 64 * 1024

_HTML_ERRORS: Final[dict[int, tuple[str, str]]] = {
    404: ("error.not_found_title", "error.not_found_text"),
    405: ("error.method_title", "error.method_text"),
    503: ("error.unavailable_title", "error.unavailable_text"),
}
_JSON_CODES: Final[dict[int, str]] = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


def create_app(
    settings: Settings,
    *,
    transport: Transport | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> Flask:
    """The application. transport defaults to http.client with the overview timeouts (app/upstream.py)."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_FORM_BYTES
    app.url_map.converters["lang"] = LanguageConverter
    api_transport = transport if transport is not None else HttpClientTransport()
    attach_context(
        app,
        AppContext(
            settings=settings,
            sessions=SessionStore(settings.session_max_entries, clock),
            users=UserApi(UpstreamClient("user-service", settings.user_service_url, api_transport)),
            photos=PhotoApi(UpstreamClient("photo-service", settings.photo_service_url, api_transport)),
            catalog=CatalogApi(
                UpstreamClient("catalog-booking-service", settings.catalog_booking_service_url, api_transport)
            ),
        ),
    )
    _register_hooks(app)
    _register_errors(app)
    _register_health(app)
    app.register_blueprint(pages.blueprint)
    app.register_blueprint(client_views.blueprint)
    app.context_processor(_template_values)
    return app


def _register_health(app: Flask) -> None:
    @app.get("/api/v1/health", provide_automatic_options=False)
    def health() -> Response:
        """Readiness check (ADR-0015 decision 10). No authentication and no call to an API."""
        return jsonify({"status": "ok"})


def _register_hooks(app: Flask) -> None:
    @app.before_request
    def _start_request() -> None:
        g.started = time.perf_counter()
        g.lang = language_from_path(request.path)
        g.request_id = request_id_for(request.headers.get("X-Request-ID"))
        set_current_request_id(g.request_id)

    @app.after_request
    def _finish_request(response: Response) -> Response:
        apply_security_headers(response)
        response.headers["X-Request-ID"] = g.get("request_id", "")
        _adopt_prefix_language(response)
        _apply_cookies(response)
        _log_request(response)
        return response


def _adopt_prefix_language(response: Response) -> None:
    """REQ-004 BR-24, AC-25: a successful page view under /en/ or /fr/ changes a stored choice that differs.

    Only GET responses with a 2xx status that are HTML count as a page view. A redirect (for example the sign-in
    redirect of a protected page) is not a page view, so it does not change the cookie. A stored choice is changed only
    when one exists and differs. A visit that matches the stored choice, or a visit with no stored choice, leaves the
    cookie.
    """
    if request.method != "GET" or not 200 <= response.status_code < 300 or response.mimetype != "text/html":
        return
    prefix = language_prefix(request.path)
    stored = language_from_cookie(request.cookies.get(LANGUAGE_COOKIE))
    if prefix is None or stored is None or stored == prefix:
        return
    g.pending_language = prefix


def _apply_cookies(response: Response) -> None:
    settings = context().settings
    pending_session = g.get(PENDING_SESSION_KEY)
    if pending_session is not None:
        response.set_cookie(
            SESSION_COOKIE,
            pending_session,
            path="/",
            secure=settings.cookie_secure,
            httponly=True,
            samesite="Lax",
        )
    pending_language = g.get(PENDING_LANGUAGE_KEY)
    if pending_language is not None:
        response.set_cookie(
            LANGUAGE_COOKIE,
            pending_language,
            max_age=LANGUAGE_COOKIE_MAX_AGE_SECONDS,
            path="/",
            secure=settings.cookie_secure,
            httponly=True,
            samesite="Lax",
        )


def _log_request(response: Response) -> None:
    started: float | None = g.get("started")
    duration_ms = 0.0 if started is None else (time.perf_counter() - started) * 1000
    route = request.url_rule.rule if request.url_rule is not None else "-"
    logger.info(
        "request_id=%s method=%s route=%s status=%d duration_ms=%.1f",
        g.get("request_id", "-"),
        request.method,
        route,
        response.status_code,
        duration_ms,
    )


def _template_values() -> dict[str, object]:
    """Values every page template can use. The session state is local; no API is called."""
    language = g.get("lang", "en")
    other = "fr" if language == "en" else "en"
    record = current_record()
    return {
        "lang": language,
        "other_lang": other,
        "t": lambda key, **values: translate(language, key, **values),
        "signed_in": record is not None,
        # The Client area link is for role USER only (BR-20, AC-18). The role is the one seen at sign-in.
        "show_client_link": record is not None and record.role == "USER",
        "csrf_token": csrf_for_forms,
        "page_key": "home",
    }


def _register_errors(app: Flask) -> None:
    @app.errorhandler(HTTPException)
    def _http_error(err: HTTPException) -> Response:
        status = err.code or 500
        if request.path.startswith(API_PREFIX):
            return _json_error(status, err)
        return _html_error(status, err)

    @app.errorhandler(Exception)
    def _unexpected(exc: Exception) -> Response:
        logger.error("request_id=%s unexpected error: %s", g.get("request_id", "-"), type(exc).__name__, exc_info=True)
        if request.path.startswith(API_PREFIX):
            return _json_body(500, "INTERNAL_ERROR", "An unexpected error occurred.")
        return message_page(500, "error.server_title", "error.server_text")


def _json_error(status: int, err: HTTPException) -> Response:
    code = _JSON_CODES.get(status)
    if code is None:
        code = "INTERNAL_ERROR" if status >= 500 else "VALIDATION_FAILED"
    return _json_body(status, code, "Request failed.", allow=_allow_header(err))


def _json_body(status: int, code: str, message: str, allow: str | None = None) -> Response:
    payload = {"error": {"code": code, "message": message, "requestId": g.get("request_id", "")}}
    response = jsonify(payload)
    response.status_code = status
    if allow is not None:
        response.headers["Allow"] = allow
    return response


def _html_error(status: int, err: HTTPException) -> Response:
    if status in _HTML_ERRORS:
        title, text = _HTML_ERRORS[status]
    elif status >= 500:
        title, text = "error.server_title", "error.server_text"
    else:
        title, text = "error.server_title", "error.generic"
    response = message_page(status, title, text)
    allow = _allow_header(err)
    if allow is not None:
        response.headers["Allow"] = allow
    return response


def _allow_header(err: HTTPException) -> str | None:
    if isinstance(err, MethodNotAllowed) and err.valid_methods:
        return ", ".join(sorted(err.valid_methods))
    return None
