"""Business rules of the photo-service (REQ-002; photo-service design sections 2, 4, 5 and 6).

Order of checks for a photo-scoped request: authentication (in the route), malformed photo ID (404 for every role),
role and ownership (403, or 404 for an ADMIN and a well-formed unknown ID), body validation (400), selected user check
(400 NOT_SELECTABLE, or 503), then the write. Nothing is written when an earlier check fails (AC-12, AC-13, AC-20).

Writes follow ADR-0008 decision 2: a new file is written and fsynced first; the row change is committed in one short
transaction; a file that is no longer referenced is deleted after the commit.
"""

from __future__ import annotations

import base64
import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from app import repository as repo
from app.auth import Caller, Role
from app.db import Database
from app.errors import ApiError, DetailCode, ErrorCode, FieldError, access_denied, photo_not_found, validation_failed
from app.media import PreparedPhoto, prepare_photo
from app.paging import PAGE_SIZE, Cursor, decode_cursor, encode_cursor
from app.repository import PhotoRecord, PhotoView
from app.storage import PhotoFileStore
from app.userclient import UserServiceClient
from app.util import Clock, canonical_uuid, format_timestamp, new_id, parse_json_object
from app.validation import parse_create, parse_replace, parse_update
from app.views import admin_view, view_for_role
from app.workers import BoundedWorkers

ACTIVE: Final = "ACTIVE"

logger = logging.getLogger("photo_service.service")

# Reads the request body. The body is read only after the role and ownership checks pass, so a refused caller
# never has its body read or parsed (a USER who posts an oversized body gets 403, not 400).
BodyReader = Callable[[], bytes]


@dataclass(frozen=True)
class PhotoPage:
    items: list[dict[str, Any]]
    next_cursor: str | None


class PhotoService:
    def __init__(
        self,
        db: Database,
        store: PhotoFileStore,
        workers: BoundedWorkers,
        users: UserServiceClient,
        clock: Clock,
    ) -> None:
        self._db = db
        self._store = store
        self._workers = workers
        self._users = users
        self._clock = clock

    # ----- reads: the selected USER, or the ADMIN who uploaded the photo -----

    def list_visible(self, caller: Caller, cursor_text: str | None) -> PhotoPage:
        """One page of visible photos, newest first. The page size is fixed at PAGE_SIZE (BR-16)."""
        cursor = decode_cursor(cursor_text)
        with self._db.read() as conn:
            rows = repo.list_page(conn, caller, cursor, PAGE_SIZE + 1)
        page = rows[:PAGE_SIZE]
        next_cursor = None
        if len(rows) > PAGE_SIZE:
            last = page[-1].photo
            next_cursor = encode_cursor(Cursor(uploaded_at=last.uploaded_at, item_id=last.id))
        return PhotoPage(items=[view_for_role(caller.role, item) for item in page], next_cursor=next_cursor)

    def get_visible(self, caller: Caller, photo_id: str) -> dict[str, Any]:
        with self._db.read() as conn:
            view = _readable(conn, caller, photo_id)
        return view_for_role(caller.role, view)

    def get_content(self, caller: Caller, photo_id: str) -> dict[str, str]:
        view = self._readable_view(caller, photo_id)
        try:
            content = self._store.read(view.photo.storage_key)
        except FileNotFoundError:
            # A concurrent replace or delete removed the file after the row was read. Answer from the new state:
            # the new content, or 404 / 403 as the rules say. The row is read once more; a second miss is a fault.
            logger.info("photo file was replaced or removed during the read; re-reading the row once")
            view = self._readable_view(caller, photo_id)
            content = self._store.read(view.photo.storage_key)
        return {
            "contentBase64": base64.b64encode(content).decode("ascii"),
            "contentType": str(view.photo.content_type),
        }

    def neighbours(self, caller: Caller, photo_id: str) -> dict[str, Any]:
        """The photos before and after this one in the caller's visible order. Never wraps (BR-17)."""
        with self._db.read() as conn:
            view = _readable(conn, caller, photo_id)
            newer = repo.neighbour_newer(conn, caller, view.photo)
            older = repo.neighbour_older(conn, caller, view.photo)
        return {
            "previous": None if newer is None else view_for_role(caller.role, newer),
            "next": None if older is None else view_for_role(caller.role, older),
        }

    # ----- ADMIN: upload, change, replace, delete -----

    def upload(self, caller: Caller, authorization: str | None, read_body: BodyReader) -> dict[str, Any]:
        """Store a new photo (BR-1, BR-11, BR-13, BR-22; AC-1, AC-12, AC-13, AC-22, AC-23)."""
        _require_admin(caller)
        request = parse_create(parse_json_object(read_body()))
        prepared = self._workers.run(prepare_photo, request.content_base64)
        if request.selected_user_id is not None:
            self._require_selectable(authorization, request.selected_user_id)
        key = self._workers.run(self._store.write_new, prepared.content, prepared.content_type)
        now = self._timestamp()
        record = PhotoRecord(
            id=new_id(),
            uploaded_by_user_id=caller.id,
            selected_user_id=request.selected_user_id,
            name=request.name,
            storage_key=key,
            content_type=prepared.content_type,
            size_bytes=prepared.uploaded_size,
            uploaded_at=now,
            updated_at=now,
        )
        try:
            with self._db.write() as conn:
                repo.insert_photo(conn, record)
        except Exception:
            self._store.delete(key)
            raise
        return admin_view(PhotoView(photo=record, liked_by_me=False, like_count=0))

    def update(self, caller: Caller, authorization: str | None, photo_id: str, read_body: BodyReader) -> dict[str, Any]:
        """Change the name and/or the selected user (BR-12, BR-13; AC-14, AC-21, AC-27).

        A change of the selected user, or its removal, deletes the likes of the photo (owner decision Q9).
        """
        with self._db.read() as conn:
            owned = _owned(conn, caller, photo_id)
        request = parse_update(parse_json_object(read_body()))
        if request.selected_user_id is not None:
            self._require_selectable(authorization, request.selected_user_id)
        now = self._timestamp()
        with self._db.write() as conn:
            current = repo.find_record(conn, owned.photo.id)
            if current is None:
                raise photo_not_found()
            selected = request.selected_user_id if request.selection_given else current.selected_user_id
            selection_changed = request.selection_given and selected != current.selected_user_id
            if repo.update_selection_and_name(conn, current.id, selected, request.name, now) == 0:
                raise photo_not_found()
            if selection_changed:
                repo.delete_likes(conn, current.id)
            view = repo.find_view(conn, current.id, caller)
            if view is None:
                raise photo_not_found()
        return admin_view(view)

    def replace_file(self, caller: Caller, photo_id: str, read_body: BodyReader) -> dict[str, Any]:
        """Replace the file of a photo (BR-11, BR-12, BR-23, BR-24; AC-20, AC-28). Deletes the likes (owner Q9)."""
        with self._db.read() as conn:
            owned = _owned(conn, caller, photo_id)
        request = parse_replace(parse_json_object(read_body()))
        prepared = self._workers.run(prepare_photo, request.content_base64)
        new_key = self._workers.run(self._store.write_new, prepared.content, prepared.content_type)
        now = self._timestamp()
        try:
            old_key, view = self._swap_file(caller, owned.photo.id, new_key, prepared, request.name, now)
        except Exception:
            self._store.delete(new_key)
            raise
        self._store.delete(old_key)
        return admin_view(view)

    def delete(self, caller: Caller, photo_id: str) -> str:
        """Delete a photo, its likes and its file (BR-23; AC-19). Returns the photo ID.

        The storage key is read inside the write transaction, not before it, so a replace that committed in between
        is seen here and the file it made live is the one removed (BR-24; ADR-0008 decision 2).
        """
        with self._db.read() as conn:
            owned = _owned(conn, caller, photo_id)
        with self._db.write() as conn:
            current = repo.find_record(conn, owned.photo.id)
            if current is None:
                raise photo_not_found()
            repo.delete_likes(conn, current.id)
            if repo.delete_photo(conn, current.id) == 0:
                raise photo_not_found()
            storage_key = current.storage_key
        self._store.delete(storage_key)
        return current.id

    def like_count(self, caller: Caller, photo_id: str) -> tuple[str, int]:
        """The like count of a photo, for its ADMIN uploader (BR-20; AC-17, AC-18)."""
        with self._db.read() as conn:
            view = _owned(conn, caller, photo_id)
        return view.photo.id, view.like_count

    def liked_photos(self, caller: Caller, user_id_text: str | None, cursor_text: str | None) -> PhotoPage:
        """Names of the caller's photos that a user liked, newest first (BR-20; AC-17). ADMIN only."""
        _require_admin(caller)
        user_id = _user_id_query(user_id_text)
        cursor = decode_cursor(cursor_text)
        with self._db.read() as conn:
            rows = repo.liked_photos_page(conn, caller.id, user_id, cursor, PAGE_SIZE + 1)
        page = rows[:PAGE_SIZE]
        next_cursor = None
        if len(rows) > PAGE_SIZE:
            last = page[-1]
            next_cursor = encode_cursor(Cursor(uploaded_at=last.uploaded_at, item_id=last.photo_id))
        items = [{"photoId": row.photo_id, "name": row.name} for row in page]
        return PhotoPage(items=items, next_cursor=next_cursor)

    # ----- likes: the selected USER only -----

    def like(self, caller: Caller, photo_id: str) -> tuple[str, bool]:
        """Record the caller's like. Returns the photo ID and True when the like is new (BR-9, BR-18; AC-8, AC-9)."""
        now = self._timestamp()
        with self._db.write() as conn:
            view = _selected_for(conn, caller, photo_id)
            created = repo.insert_like(conn, view.photo.id, caller.id, now)
        return view.photo.id, created

    def unlike(self, caller: Caller, photo_id: str) -> str:
        """Remove the caller's like. An absent like is not an error (BR-19; AC-10)."""
        with self._db.write() as conn:
            view = _selected_for(conn, caller, photo_id)
            repo.delete_like(conn, view.photo.id, caller.id)
        return view.photo.id

    # ----- helpers -----

    def _swap_file(
        self,
        caller: Caller,
        photo_id: str,
        new_key: str,
        prepared: PreparedPhoto,
        name: str | None,
        now: str,
    ) -> tuple[str, PhotoView]:
        """Point the photo at the new file in one short write transaction. Returns the key it replaced and the view.

        The current storage key is read inside the transaction, not before it. Writes are serialised by BEGIN
        IMMEDIATE, so a concurrent replace that committed first is seen here, and the file this transaction replaces
        is the one that is actually referenced (BR-24; ADR-0008 decision 2).
        """
        with self._db.write() as conn:
            current = repo.find_record(conn, photo_id)
            if current is None:
                raise photo_not_found()
            if current.uploaded_by_user_id != caller.id:
                raise access_denied()
            changed = repo.replace_file(
                conn,
                current.id,
                new_key,
                prepared.content_type,
                prepared.uploaded_size,
                now,
                name,
            )
            if changed == 0:
                raise photo_not_found()
            repo.delete_likes(conn, current.id)
            view = repo.find_view(conn, current.id, caller)
            if view is None:
                raise photo_not_found()
        return current.storage_key, view

    def _readable_view(self, caller: Caller, photo_id: str) -> PhotoView:
        """The photo, if the caller may read it, in a short read transaction of its own."""
        with self._db.read() as conn:
            return _readable(conn, caller, photo_id)

    def _require_selectable(self, authorization: str | None, user_id: str) -> None:
        """The selected user must exist, have role USER and be ACTIVE (BR-13, BR-14; AC-13). Calls user-service."""
        if authorization is None:
            raise ApiError(401, ErrorCode.AUTHENTICATION_REQUIRED, "Authentication is required.")
        account = self._users.user_by_id(authorization, user_id)
        if account is None or account.role != Role.USER or account.account_status != ACTIVE:
            raise validation_failed(
                [FieldError("selectedUserId", DetailCode.NOT_SELECTABLE, "The selected user must be an active USER.")]
            )

    def _timestamp(self) -> str:
        return format_timestamp(self._clock())


def _require_admin(caller: Caller) -> None:
    if caller.role is not Role.ADMIN:
        raise access_denied()


def _require_photo_id(photo_id: str) -> str:
    """A malformed photo ID is 404 PHOTO_NOT_FOUND for every role, after authentication (design section 2)."""
    canonical = canonical_uuid(photo_id)
    if canonical is None:
        raise photo_not_found()
    return canonical


def _find_or_refuse(conn: sqlite3.Connection, caller: Caller, photo_id: str) -> PhotoView:
    """The photo with the caller's like fields. A missing photo is 404 for an ADMIN and 403 for a USER (AC-7, BR-4)."""
    canonical = _require_photo_id(photo_id)
    view = repo.find_view(conn, canonical, caller)
    if view is None:
        if caller.role is Role.ADMIN:
            raise photo_not_found()
        raise access_denied()
    return view


def _readable(conn: sqlite3.Connection, caller: Caller, photo_id: str) -> PhotoView:
    """The photo, if the caller may read it: the selected USER, or the ADMIN who uploaded it (BR-3, BR-4)."""
    view = _find_or_refuse(conn, caller, photo_id)
    if caller.role is Role.ADMIN:
        allowed = view.photo.uploaded_by_user_id == caller.id
    else:
        allowed = view.photo.selected_user_id == caller.id
    if not allowed:
        raise access_denied()
    return view


def _owned(conn: sqlite3.Connection, caller: Caller, photo_id: str) -> PhotoView:
    """The photo, if the caller is the ADMIN who uploaded it (BR-12; AC-18)."""
    view = _find_or_refuse(conn, caller, photo_id)
    if caller.role is not Role.ADMIN or view.photo.uploaded_by_user_id != caller.id:
        raise access_denied()
    return view


def _selected_for(conn: sqlite3.Connection, caller: Caller, photo_id: str) -> PhotoView:
    """The photo, if the caller is the USER it is selected to. An ADMIN may never like (AC-7)."""
    view = _find_or_refuse(conn, caller, photo_id)
    if caller.role is not Role.USER or view.photo.selected_user_id != caller.id:
        raise access_denied()
    return view


def _user_id_query(value: str | None) -> str:
    """The userId query parameter of GET /photo-likes: required and a UUID (contract: 400 on userId)."""
    if value is None:
        raise validation_failed([FieldError("userId", DetailCode.REQUIRED, "The query parameter userId is required.")])
    canonical = canonical_uuid(value)
    if canonical is None:
        raise validation_failed([FieldError("userId", DetailCode.INVALID, "The userId must be a UUID.")])
    return canonical
