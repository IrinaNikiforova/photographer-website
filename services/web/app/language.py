"""Language choice: URL prefix, stored choice cookie and the root redirect (REQ-004 BR-1 to BR-3; ADR-0014 decision 11).

- The URL prefix (/en/ or /fr/) sets the language of the page (BR-2).
- The choice is stored in a cookie when the visitor switches language (BR-3). The cookie name and attributes are
  a pending decision (OI-68); the values here are a working assumption until the owner confirms them.
- "/" opens the stored language, or English when no valid choice is stored. Accept-Language is never read.
- A stored choice that differs from the URL prefix (REQ-004 BR-24, AC-25, OQ-147) is changed to the prefix by a
  successful GET page view under /en/ or /fr/ (app/factory.py, after_request). The prefix sets the page language.
  A plain visit whose prefix matches the stored choice does not change the cookie. A visit with no stored choice
  does not create one (BR-3: the choice is stored when the visitor switches language).
"""

from __future__ import annotations

from typing import Final

from app.i18n import DEFAULT_LANGUAGE, LANGUAGES

# Working name for the language cookie (OI-68, open). It is not the session cookie and holds no token.
LANGUAGE_COOKIE: Final = "gn_lang"
LANGUAGE_COOKIE_MAX_AGE_SECONDS: Final = 365 * 24 * 3600

# Pages that the language switch can return to. The switch never takes a free URL (no open redirect).
SWITCHABLE_PAGES: Final[dict[str, str]] = {
    "home": "pages.home",
    "about": "pages.about",
    "packages": "pages.packages",
    "sign-in": "pages.sign_in",
    "register": "pages.register",
    "client": "client.client_area",
}
DEFAULT_SWITCH_PAGE: Final = "home"


def language_from_cookie(value: str | None) -> str | None:
    """The stored language, or None when the cookie is absent or holds an unknown value."""
    if value in LANGUAGES:
        return value
    return None


def language_prefix(path: str) -> str | None:
    """The language of the URL prefix (/en/... or /fr/...), or None when the path has no language prefix."""
    segment = path.lstrip("/").split("/", 1)[0]
    return segment if segment in LANGUAGES else None


def language_from_path(path: str) -> str:
    """The language of the URL prefix (/en/... or /fr/...), or the default for any other path."""
    return language_prefix(path) or DEFAULT_LANGUAGE


def root_language(cookie_value: str | None) -> str:
    """The language the site root opens: the stored choice, or English when none is stored (BR-3, AC-1)."""
    return language_from_cookie(cookie_value) or DEFAULT_LANGUAGE
