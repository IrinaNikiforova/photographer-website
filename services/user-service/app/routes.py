"""Endpoint table. Paths and methods follow docs/architecture/openapi/user-service.yaml.

Each view checks the request content type (body endpoints), then the caller's token, then calls the
service layer. Errors are raised as ApiError and rendered by app.web.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any

from flask import Flask, Response, request

from app.accounts import AccountService, user_not_found
from app.db import Database
from app.errors import ApiError, ErrorCode
from app.lookups import OUTCOME_FOUND, OUTCOME_NOT_FOUND, OUTCOME_REFUSED, LookupService, log_outcome, require_admin
from app.repository import UserRecord
from app.sessions import SessionService
from app.util import NO_STORE_HEADERS, bearer_token
from app.views import admin_view, deleted_view, view_for_caller
from app.web import current_request_id, json_response, require_json_body

API_PREFIX = "/api/v1"


@dataclass(frozen=True)
class Services:
    db: Database
    accounts: AccountService
    sessions: SessionService
    lookups: LookupService


def _required_caller(sessions: SessionService) -> UserRecord:
    token = bearer_token(request.headers.get("Authorization"))
    if token is None:
        raise ApiError(401, ErrorCode.AUTHENTICATION_REQUIRED, "Authentication is required.")
    return sessions.authenticate(token)


def _optional_caller(sessions: SessionService) -> UserRecord | None:
    token = bearer_token(request.headers.get("Authorization"))
    return None if token is None else sessions.authenticate(token)


def _with_json_body[**P](view: Callable[P, Response]) -> Callable[P, Response]:
    """Check the body content type before the view runs (and before authentication)."""

    @wraps(view)
    def checked(*args: P.args, **kwargs: P.kwargs) -> Response:
        require_json_body()
        return view(*args, **kwargs)

    return checked


def register_routes(app: Flask, services: Services) -> None:
    accounts = services.accounts
    sessions = services.sessions
    lookups = services.lookups
    db = services.db

    def add(
        rule: str,
        endpoint: str,
        view: Callable[..., Response],
        methods: list[str],
        *,
        body: bool = False,
    ) -> None:
        handler = _with_json_body(view) if body else view
        # Automatic OPTIONS is disabled: an undefined method, OPTIONS included, gets 405 with Allow.
        app.add_url_rule(rule, endpoint=endpoint, view_func=handler, methods=methods, provide_automatic_options=False)

    def health() -> Response:
        try:
            db.ping()
        except sqlite3.Error as exc:
            raise ApiError(503, ErrorCode.SERVICE_UNAVAILABLE, "The service is temporarily unavailable.") from exc
        return json_response({"status": "ok"}, 200)

    def create_user() -> Response:
        caller = _optional_caller(sessions)
        user = accounts.create_user(caller, request.get_data())
        return json_response(view_for_caller(caller.role if caller else "USER", user), 201)

    def get_me() -> Response:
        caller = _required_caller(sessions)
        return json_response(view_for_caller(caller.role, caller), 200)

    def get_user(user_id: str) -> Response:
        caller = _required_caller(sessions)
        user = accounts.get_user(caller, user_id)
        return json_response(view_for_caller(caller.role, user), 200)

    def update_user(user_id: str) -> Response:
        caller = _required_caller(sessions)
        user = accounts.update_user(caller, user_id, request.get_data())
        return json_response(view_for_caller(caller.role, user), 200)

    def delete_user(user_id: str) -> Response:
        caller = _required_caller(sessions)
        deleted_id = accounts.delete_user(caller, user_id)
        return json_response(deleted_view(deleted_id), 200)

    def set_password(user_id: str) -> Response:
        caller = _required_caller(sessions)
        user = accounts.change_password(caller, user_id, request.get_data())
        return json_response(view_for_caller(caller.role, user), 200)

    def create_session() -> Response:
        result = sessions.login(request.get_data())
        payload: dict[str, Any] = {
            "accessToken": result.access_token,
            "tokenType": "Bearer",
            "expiresIn": result.expires_in,
        }
        return json_response(payload, 200, NO_STORE_HEADERS)

    def lookup_user_by_email() -> Response:
        """Check order (ADR-0012 decision 5, design 5.10): 401, 403, 415, 400, then the lookup (200 or 404).

        A refused USER or anonymous request is not logged (OQ-096 b). An ADMIN's refusal (415, 400) and outcomes are.
        """
        caller = _required_caller(sessions)
        require_admin(caller)
        try:
            require_json_body()
            found = lookups.find_by_email(request.get_data())
        except ApiError as err:
            log_outcome(caller.id, OUTCOME_REFUSED, err.status, current_request_id())
            raise
        request_id = current_request_id()
        if found is None:
            log_outcome(caller.id, OUTCOME_NOT_FOUND, 404, request_id)
            raise user_not_found()
        log_outcome(caller.id, OUTCOME_FOUND, 200, request_id)
        return json_response(admin_view(found), 200, NO_STORE_HEADERS)

    base = API_PREFIX
    add(f"{base}/health", "health", health, ["GET"])
    add(f"{base}/users", "create_user", create_user, ["POST"], body=True)
    add(f"{base}/users/me", "get_me", get_me, ["GET"])
    add(f"{base}/users/<userId:user_id>", "get_user", get_user, ["GET"])
    add(f"{base}/users/<userId:user_id>", "update_user", update_user, ["PATCH"], body=True)
    add(f"{base}/users/<userId:user_id>", "delete_user", delete_user, ["DELETE"])
    add(f"{base}/users/<userId:user_id>/password", "set_password", set_password, ["PUT"], body=True)
    add(f"{base}/sessions", "create_session", create_session, ["POST"], body=True)
    # Not body=True: the content type is checked after the role (403 before 415), so the view checks it.
    add(f"{base}/user-lookups", "lookup_user_by_email", lookup_user_by_email, ["POST"])
