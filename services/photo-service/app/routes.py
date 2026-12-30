"""Endpoint table. Paths and methods follow docs/architecture/openapi/photo-service.yaml.

Each view checks the request content type (body endpoints), then the caller's token (user-service), then calls the
service layer. Errors are raised as ApiError and rendered by app.web.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from flask import Flask, Response, request

from app.auth import Authenticator, Caller
from app.db import Database
from app.errors import DetailCode, service_unavailable, unsupported_file
from app.service import PhotoService
from app.web import MAX_BODY_BYTES, json_response, require_json_body

API_PREFIX = "/api/v1"
PHOTO_PATH = f"{API_PREFIX}/photos/<photo_id>"


@dataclass(frozen=True)
class Services:
    db: Database
    auth: Authenticator
    photos: PhotoService


def register_routes(app: Flask, services: Services) -> None:
    auth = services.auth
    photos = services.photos
    db = services.db

    def add(
        rule: str,
        endpoint: str,
        view: Callable[..., Response],
        methods: list[str],
        *,
        body: bool = False,
    ) -> None:
        handler = require_json_body(view) if body else view
        # Automatic OPTIONS is disabled: an undefined method, OPTIONS included, gets 405 with Allow.
        app.add_url_rule(rule, endpoint=endpoint, view_func=handler, methods=methods, provide_automatic_options=False)

    def caller() -> Caller:
        return auth.authenticate(request.headers.get("Authorization"))

    def body() -> bytes:
        """The raw request body of PATCH, read by the service only after its role and ownership checks.

        PATCH has no 14,000,000-byte limit (BR-27); only the Waitress transport ceiling applies.
        """
        return request.get_data()

    def bounded_body() -> bytes:
        """The raw body of an upload or a replacement, read after the role and ownership checks (BR-27, AC-29).

        A body above MAX_BODY_BYTES is refused as FILE_TOO_LARGE on contentBase64 before any JSON parsing, so nothing
        is stored or changed, whatever the size of the decoded file. A declared Content-Length above the limit is
        refused before the body is read into memory; a body without Content-Length is checked after it is read.
        """
        declared = request.content_length
        if declared is not None and declared > MAX_BODY_BYTES:
            raise unsupported_file(DetailCode.FILE_TOO_LARGE, "The request body is too large.")
        raw = request.get_data()
        if len(raw) > MAX_BODY_BYTES:
            raise unsupported_file(DetailCode.FILE_TOO_LARGE, "The request body is too large.")
        return raw

    def health() -> Response:
        try:
            db.ping()
        except sqlite3.Error as exc:
            raise service_unavailable() from exc
        return json_response({"status": "ok"}, 200)

    def list_photos() -> Response:
        page = photos.list_visible(caller(), request.args.get("cursor"))
        return json_response({"items": page.items, "nextCursor": page.next_cursor}, 200)

    def upload_photo() -> Response:
        who = caller()
        created = photos.upload(who, request.headers.get("Authorization"), bounded_body)
        return json_response(created, 201)

    def get_photo(photo_id: str) -> Response:
        return json_response(photos.get_visible(caller(), photo_id), 200)

    def update_photo(photo_id: str) -> Response:
        who = caller()
        updated = photos.update(who, request.headers.get("Authorization"), photo_id, body)
        return json_response(updated, 200)

    def delete_photo(photo_id: str) -> Response:
        deleted_id = photos.delete(caller(), photo_id)
        return json_response({"id": deleted_id, "deleted": True}, 200)

    def get_photo_content(photo_id: str) -> Response:
        return json_response(photos.get_content(caller(), photo_id), 200)

    def replace_photo_file(photo_id: str) -> Response:
        who = caller()
        replaced = photos.replace_file(who, photo_id, bounded_body)
        return json_response(replaced, 200)

    def get_neighbours(photo_id: str) -> Response:
        return json_response(photos.neighbours(caller(), photo_id), 200)

    def get_like_count(photo_id: str) -> Response:
        canonical_id, count = photos.like_count(caller(), photo_id)
        return json_response({"photoId": canonical_id, "likeCount": count}, 200)

    def like_photo(photo_id: str) -> Response:
        canonical_id, created = photos.like(caller(), photo_id)
        return json_response({"photoId": canonical_id, "liked": True}, 201 if created else 200)

    def unlike_photo(photo_id: str) -> Response:
        canonical_id = photos.unlike(caller(), photo_id)
        return json_response({"photoId": canonical_id, "liked": False}, 200)

    def list_liked_photos() -> Response:
        page = photos.liked_photos(caller(), request.args.get("userId"), request.args.get("cursor"))
        return json_response({"items": page.items, "nextCursor": page.next_cursor}, 200)

    add(f"{API_PREFIX}/health", "health", health, ["GET"])
    add(f"{API_PREFIX}/photos", "list_photos", list_photos, ["GET"])
    add(f"{API_PREFIX}/photos", "upload_photo", upload_photo, ["POST"], body=True)
    add(PHOTO_PATH, "get_photo", get_photo, ["GET"])
    add(PHOTO_PATH, "update_photo", update_photo, ["PATCH"], body=True)
    add(PHOTO_PATH, "delete_photo", delete_photo, ["DELETE"])
    add(f"{PHOTO_PATH}/content", "get_photo_content", get_photo_content, ["GET"])
    add(f"{PHOTO_PATH}/file", "replace_photo_file", replace_photo_file, ["PUT"], body=True)
    add(f"{PHOTO_PATH}/neighbours", "get_neighbours", get_neighbours, ["GET"])
    add(f"{PHOTO_PATH}/likes", "get_like_count", get_like_count, ["GET"])
    add(f"{PHOTO_PATH}/likes/me", "like_photo", like_photo, ["PUT"])
    add(f"{PHOTO_PATH}/likes/me", "unlike_photo", unlike_photo, ["DELETE"])
    add(f"{API_PREFIX}/photo-likes", "list_liked_photos", list_liked_photos, ["GET"])
