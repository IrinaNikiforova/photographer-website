"""Public pages: root redirect, Home, About, Packages, Sign in, Register, Sign out and language switch.

Each route is one page in one language. The language is the URL prefix (REQ-004 BR-2). Every API call is listed in
docs/architecture/frontend.md section 6 and is made through app/backends.py.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Final

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from app.backends import ApiRejected, ApiUnavailable
from app.error_map import cursor_refused, register_message_keys, sign_in_message_key
from app.i18n import is_supported
from app.language import DEFAULT_SWITCH_PAGE, LANGUAGE_COOKIE, SWITCHABLE_PAGES, root_language
from app.responses import form_check_page, unavailable_page
from app.web_state import (
    context,
    current_record,
    cursor_argument,
    end_session,
    form_is_trusted,
    start_signed_in,
)

blueprint = Blueprint("pages", __name__)

DATE_PATTERN: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
REGISTER_SUCCESS_KEY: Final = "register.success"


@blueprint.get("/", provide_automatic_options=False)
def root() -> Response:
    """Opens the stored language, or English when none is stored. Accept-Language is not read (BR-3, AC-1)."""
    language = root_language(request.cookies.get(LANGUAGE_COOKIE))
    return redirect(url_for("pages.home", lang=language), code=302)


@blueprint.get("/language/<target>", provide_automatic_options=False)
def switch_language(target: str) -> Response:
    """Stores the language choice in a cookie and returns to a page of the site (BR-3, BR-6)."""
    if not is_supported(target):
        abort(404)
    endpoint = SWITCHABLE_PAGES.get(
        request.args.get("page", DEFAULT_SWITCH_PAGE), SWITCHABLE_PAGES[DEFAULT_SWITCH_PAGE]
    )
    g.pending_language = target
    return redirect(url_for(endpoint, lang=target), code=303)


@blueprint.get("/<lang:lang>/", provide_automatic_options=False)
def home(lang: str) -> str:
    return render_template("home.html", page_key="home")


@blueprint.get("/<lang:lang>/about", provide_automatic_options=False)
def about(lang: str) -> str:
    # The bio and name come from the i18n dictionaries. Statistics and contact details are not shown: the owner has
    # not supplied them (OQ-146).
    return render_template("about.html", page_key="about")


@blueprint.get("/<lang:lang>/packages", provide_automatic_options=False)
def packages(lang: str) -> Response | str:
    """Published packages (REQ-004 AC-5, BR-12, BR-14). Time slots and booking are not in this delivery.

    The token of a signed-in visitor is sent, so a BLOCKED account is refused here (BR-13). The catalog also returns
    DRAFT packages to an ADMIN, so only PUBLISHED items are shown.
    """
    record = current_record()
    token = record.access_token if record is not None else None
    cursor = cursor_argument()
    try:
        page = context().catalog.list_packages(cursor, token)
    except ApiRejected as exc:
        if exc.status == 401 and token is not None:
            end_session()
            return redirect(url_for("pages.sign_in", lang=lang))
        if cursor is not None and cursor_refused(exc):
            # A cursor the API does not accept (for example one from an old link) opens the first page.
            return redirect(url_for("pages.packages", lang=lang))
        return unavailable_page()
    except ApiUnavailable:
        return unavailable_page()
    published = [item for item in page.items if item.state == "PUBLISHED"]
    return render_template(
        "packages.html",
        page_key="packages",
        packages=published,
        next_cursor=page.next_cursor,
    )


@blueprint.route("/<lang:lang>/sign-in", methods=["GET", "POST"], provide_automatic_options=False)
def sign_in(lang: str) -> Response | str:
    if request.method == "GET":
        return _sign_in_form([], "")
    if not form_is_trusted():
        return form_check_page()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    if not email or not password:
        return _sign_in_form(["sign_in.required"], email)
    users = context().users
    try:
        login = users.create_session(email, password)
    except ApiRejected as exc:
        return _sign_in_form([sign_in_message_key(exc)], email)
    except ApiUnavailable:
        return unavailable_page()
    try:
        me = users.get_current_user(login.access_token)
    except ApiRejected as exc:
        return _sign_in_form([sign_in_message_key(exc)], email)
    except ApiUnavailable:
        return unavailable_page()
    start_signed_in(login.access_token, login.expires_in, me.role)
    # Both roles go to the Client area page. It shows the admin notice to an ADMIN (BR-20, AC-18) and the photos to a
    # USER. The 303 redirect means a refresh does not send the sign-in form again.
    return redirect(url_for("client.client_area", lang=lang), code=303)


@blueprint.route("/<lang:lang>/register", methods=["GET", "POST"], provide_automatic_options=False)
def register(lang: str) -> Response | str:
    if request.method == "GET":
        return _register_form([], {}, success=False)
    if not form_is_trusted():
        return form_check_page()
    values = {
        "firstName": request.form.get("firstName", "").strip(),
        "lastName": request.form.get("lastName", "").strip(),
        "dateOfBirth": request.form.get("dateOfBirth", "").strip(),
        "email": request.form.get("email", "").strip(),
    }
    password = request.form.get("password", "")
    if not all(values.values()) or not password:
        return _register_form(["register.required"], values, success=False)
    if not _is_calendar_date(values["dateOfBirth"]):
        return _register_form(["register.date_invalid"], values, success=False)
    try:
        context().users.create_user({**values, "password": password})
    except ApiRejected as exc:
        return _register_form(register_message_keys(exc), values, success=False)
    except ApiUnavailable:
        return unavailable_page()
    # The same success text for a new and for an already used e-mail (REQ-004 BR-18, AC-13, AC-14).
    return _register_form([], {}, success=True)


@blueprint.post("/<lang:lang>/sign-out", provide_automatic_options=False)
def sign_out(lang: str) -> Response:
    """Local sign-out only: the browser record is dropped and no API is called (ADR-0014 decision 10)."""
    if not form_is_trusted():
        return form_check_page()
    end_session()
    return redirect(url_for("pages.sign_in", lang=lang), code=303)


def _is_calendar_date(value: str) -> bool:
    if DATE_PATTERN.fullmatch(value) is None:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _sign_in_form(error_keys: list[str], email: str) -> str:
    return render_template("sign_in.html", page_key="sign-in", error_keys=error_keys, email=email)


def _register_form(error_keys: list[str], values: dict[str, str], *, success: bool) -> str:
    success_key = REGISTER_SUCCESS_KEY if success else None
    return render_template(
        "register.html",
        page_key="register",
        error_keys=error_keys,
        values=values,
        success_key=success_key,
    )
