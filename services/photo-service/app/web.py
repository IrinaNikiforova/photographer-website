"""HTTP layer: the Flask application with the common error body, request IDs and JSON responses.

Flask routes the requests (app/routes.py); Waitress serves them (app/server.py), as decided in ADR-0005.
Every error response produced by this application uses the error body of the OpenAPI contract (overview 3.5),
including errors raised by Flask and Werkzeug (unknown path, wrong method).
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
import uuid
from collections.abc import Callable, Mapping
from functools import wraps
from typing import Any, Final

from flask import Flask, Response, g, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed

from app.errors import ApiError, ErrorCode, internal_error, service_unavailable

logger = logging.getLogger("photo_service.http")

# Application limit for the request body of an upload or a file replacement (BR-27, AC-29; ADR-0008 decision 3).
# It is checked by the body readers of those two endpoints (app/routes.py), not by Flask, so PATCH is not affected.
# Waitress's transport ceiling (16 MiB, app/server.py) is above it and is the only limit for other bodies.
MAX_BODY_BYTES: Final = 14_000_000
_REQUEST_ID_PATTERN: Final = re.compile(r"[A-Za-z0-9._-]{1,128}")


def request_id_for(client_value: str | None) -> str:
    """Echo a well-formed client X-Request-ID, otherwise generate one (overview section 3.5)."""
    if client_value is not None and _REQUEST_ID_PATTERN.fullmatch(client_value):
        return client_value
    return str(uuid.uuid4())


def error_payload(err: ApiError, request_id: str) -> dict[str, Any]:
    error: dict[str, Any] = {"code": str(err.code), "message": err.message, "requestId": request_id}
    if err.details:
        error["details"] = [
            {"field": item.field, "code": str(item.code), "message": item.message} for item in err.details
        ]
    return {"error": error}


def json_response(payload: Mapping[str, Any], status: int, headers: Mapping[str, str] | None = None) -> Response:
    """A JSON response with the service's Content-Type. Extra headers are added as given."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    response = Response(body, status=status)
    response.headers["Content-Type"] = "application/json; charset=utf-8"
    for name, value in (headers or {}).items():
        response.headers[name] = value
    return response


def error_response(err: ApiError, request_id: str) -> Response:
    headers = dict(err.headers)
    headers["X-Request-ID"] = request_id
    return json_response(error_payload(err, request_id), err.status, headers)


def require_json_body[**P](view: Callable[P, Response]) -> Callable[P, Response]:
    """Body endpoints accept only application/json. Checked before authentication, as in user-service."""

    @wraps(view)
    def checked(*args: P.args, **kwargs: P.kwargs) -> Response:
        if request.mimetype != "application/json":
            raise ApiError(415, ErrorCode.UNSUPPORTED_MEDIA_TYPE, "Content-Type must be application/json.")
        return view(*args, **kwargs)

    return checked


def current_request_id() -> str:
    """The request ID of the request being handled: the echoed or generated X-Request-ID."""
    request_id: str | None = g.get("request_id")
    return request_id if request_id is not None else request_id_for(None)


def _http_error(err: HTTPException) -> ApiError:
    """Map a Flask or Werkzeug HTTP error to the contract error body."""
    if isinstance(err, MethodNotAllowed):
        allowed = ", ".join(sorted(err.valid_methods or []))
        return ApiError(405, ErrorCode.METHOD_NOT_ALLOWED, "Method not allowed.", headers={"Allow": allowed})
    if err.code == 404:
        return ApiError(404, ErrorCode.NOT_FOUND, "Resource not found.")
    if err.code is not None and 400 <= err.code < 500:
        return ApiError(err.code, ErrorCode.VALIDATION_FAILED, "The request is not valid.")
    return internal_error()


def _is_lock_error(exc: sqlite3.OperationalError) -> bool:
    message = str(exc).lower()
    return "locked" in message or "busy" in message


def create_web_app() -> Flask:
    """A Flask application with the error handling, request IDs and logging of the service.

    Routes are added by app.routes.register_routes. Flask's automatic OPTIONS handling is disabled per route, so
    OPTIONS is answered with 405 like any other undefined method.
    """
    app = Flask("photo_service")
    # No Flask-level body limit: the 14,000,000-byte limit applies to upload and replacement only (BR-27), in their
    # body readers. Waitress's 16 MiB transport ceiling is the limit for every other body.
    app.config["MAX_CONTENT_LENGTH"] = None

    @app.before_request
    def _start_request() -> None:
        g.started = time.perf_counter()
        g.request_id = request_id_for(request.headers.get("X-Request-ID"))

    @app.after_request
    def _finish_request(response: Response) -> Response:
        request_id = current_request_id()
        response.headers["X-Request-ID"] = request_id
        started: float | None = g.get("started")
        duration_ms = 0.0 if started is None else (time.perf_counter() - started) * 1000
        route = request.url_rule.rule if request.url_rule is not None else "-"
        logger.info(
            "request_id=%s method=%s route=%s status=%d duration_ms=%.1f",
            request_id,
            request.method,
            route,
            response.status_code,
            duration_ms,
        )
        return response

    @app.errorhandler(ApiError)
    def _api_error(err: ApiError) -> Response:
        return error_response(err, current_request_id())

    @app.errorhandler(HTTPException)
    def _http_exception(err: HTTPException) -> Response:
        return error_response(_http_error(err), current_request_id())

    @app.errorhandler(sqlite3.OperationalError)
    def _database_error(exc: sqlite3.OperationalError) -> Response:
        request_id = current_request_id()
        if _is_lock_error(exc):
            logger.warning("request_id=%s database busy", request_id)
            return error_response(service_unavailable(), request_id)
        logger.error("request_id=%s database error: %s", request_id, type(exc).__name__)
        return error_response(internal_error(), request_id)

    @app.errorhandler(Exception)
    def _unexpected_error(exc: Exception) -> Response:
        request_id = current_request_id()
        logger.error("request_id=%s unexpected error: %s", request_id, type(exc).__name__, exc_info=exc)
        return error_response(internal_error(), request_id)

    return app
