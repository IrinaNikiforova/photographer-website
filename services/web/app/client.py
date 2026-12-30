"""Client area: greeting, photo grid with "Load more", full-size images and likes.

Requirements: REQ-004 BR-9 to BR-11 and AC-19 to AC-24.

Every page that shows account data calls GET /api/v1/users/me first, so a BLOCKED account loses the session on its
next request (ADR-0014 decision 8, REQ-004 BR-13). Only role USER sees the photos (BR-20). Selection, like counts and
the liked filter are not in this delivery.
"""

from __future__ import annotations

import base64
from uuid import UUID

from flask import Blueprint, abort, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from app.backends import ApiRejected, ApiUnavailable, CurrentUser
from app.error_map import cursor_refused
from app.responses import form_check_page, message_page, unavailable_page
from app.web_state import (
    context,
    current_record,
    cursor_argument,
    end_session,
    form_is_trusted,
)

blueprint = Blueprint("client", __name__)

SIGN_IN_ENDPOINT = "pages.sign_in"


@blueprint.get("/<lang:lang>/client", provide_automatic_options=False)
def client_area(lang: str) -> Response | str:
    record = current_record()
    if record is None:
        return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
    token = record.access_token
    try:
        me = context().users.get_current_user(token)
    except ApiRejected as exc:
        if exc.status == 401:
            end_session()
            return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
        return unavailable_page()
    except ApiUnavailable:
        return unavailable_page()
    if me.account_status != "ACTIVE":
        end_session()
        return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
    if me.role != "USER":
        return render_template("admin_notice.html", page_key="client")
    return _photo_page(lang, token, me)


def _photo_page(lang: str, token: str, me: CurrentUser) -> Response | str:
    cursor = cursor_argument()
    try:
        page = context().photos.list_photos(token, cursor)
    except ApiRejected as exc:
        if exc.status == 401:
            end_session()
            return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
        if cursor is not None and cursor_refused(exc):
            # A cursor the API does not accept opens the first page of the Client area.
            return redirect(url_for("client.client_area", lang=lang))
        return unavailable_page()
    except ApiUnavailable:
        return unavailable_page()
    return render_template(
        "client.html",
        page_key="client",
        first_name=me.first_name,
        photos=page.items,
        next_cursor=page.next_cursor,
    )


@blueprint.get("/<lang:lang>/client/photos/<uuid:photo_id>/image", provide_automatic_options=False)
def photo_image(lang: str, photo_id: UUID) -> Response:
    """Full-size image bytes for an <img> tag. Sent with private, no-store (ADR-0014 decision 7).

    A photo that is not visible to the client, or a missing session, gets 404 (REQ-004 AC-23).
    """
    record = current_record()
    if record is None:
        abort(404)
    try:
        content = context().photos.get_photo_content(record.access_token, str(photo_id))
    except ApiRejected as exc:
        if exc.status == 401:
            end_session()
        abort(404)
    except ApiUnavailable:
        abort(503)
    response = Response(base64.b64decode(content.content_base64), mimetype=content.content_type)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@blueprint.post("/<lang:lang>/client/photos/<uuid:photo_id>/likes", provide_automatic_options=False)
def set_like(lang: str, photo_id: UUID) -> Response:
    """Like (liked=true) or unlike (liked=false) one photo. No like count is shown (REQ-004 BR-11, AC-21)."""
    if not form_is_trusted():
        return form_check_page()
    record = current_record()
    if record is None:
        return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
    value = request.form.get("liked")
    if value not in {"true", "false"}:
        return message_page(400, "error.server_title", "error.generic")
    try:
        context().photos.set_liked(record.access_token, str(photo_id), value == "true")
    except ApiRejected as exc:
        if exc.status == 401:
            end_session()
            return redirect(url_for(SIGN_IN_ENDPOINT, lang=lang))
        if exc.status in {403, 404}:
            return message_page(404, "error.not_found_title", "client.photo_unavailable")
        return unavailable_page()
    except ApiUnavailable:
        return unavailable_page()
    return redirect(url_for("client.client_area", lang=lang) + f"#photo-{photo_id}", code=303)
