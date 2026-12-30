"""Shared HTML responses: the message page used for errors and placeholders, and the common refusals."""

from __future__ import annotations

from flask import Response, g, render_template

from app.i18n import translate


def message_page(status: int, title_key: str, text_key: str) -> Response:
    """A page with a translated title and text in the language of the request (REQ-004 BR-4)."""
    language: str = g.get("lang", "en")
    html = render_template(
        "message.html",
        lang=language,
        title=translate(language, title_key),
        text=translate(language, text_key),
    )
    return Response(html, status=status, mimetype="text/html")


def unavailable_page() -> Response:
    """The API could not answer in time, or answered with a server error."""
    return message_page(503, "error.unavailable_title", "error.unavailable_text")


def form_check_page() -> Response:
    """A form failed the Origin or CSRF check (ADR-0014 decision 6)."""
    return message_page(403, "error.server_title", "error.form_check_text")
