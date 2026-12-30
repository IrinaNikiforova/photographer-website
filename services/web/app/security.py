"""Form protection and browser headers (ADR-0014 decisions 6 and 7).

CSRF token: HMAC-SHA256 of the browser's session identifier, keyed with WEB_SECRET_KEY. The browser cannot read the
identifier (HttpOnly cookie), so another site cannot compute the token. Because the token depends on the identifier,
it changes at login, when the identifier is rotated.

Origin check: a POST must carry an Origin (or, when Origin is absent, a Referer) whose scheme and host equal the
host of this request. A POST with neither header is refused.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Final
from urllib.parse import urlsplit

from flask import Response

CSRF_CONTEXT: Final = b"gn-csrf-v1|"
CONTENT_SECURITY_POLICY: Final = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"


def csrf_token(secret_key: str, session_id: str) -> str:
    """The token for a form rendered for this browser identifier."""
    digest = hmac.new(secret_key.encode("utf-8"), CSRF_CONTEXT + session_id.encode("ascii"), hashlib.sha256)
    return digest.hexdigest()


def csrf_token_matches(secret_key: str, session_id: str | None, submitted: str | None) -> bool:
    """True when the submitted token is the one for this browser identifier (constant-time comparison)."""
    if session_id is None or submitted is None:
        return False
    expected = csrf_token(secret_key, session_id)
    return hmac.compare_digest(expected.encode("ascii"), submitted.encode("utf-8", errors="replace"))


def origin_matches(origin: str | None, referer: str | None, scheme: str, host: str) -> bool:
    """True when Origin (or Referer, when Origin is absent) names this site: same scheme and host and port.

    A value of "null" or a value that cannot be parsed does not match.
    """
    value = origin if origin is not None else referer
    if value is None:
        return False
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return False
    return parts.scheme == scheme and parts.netloc.lower() == host.lower()


def apply_security_headers(response: Response) -> None:
    """Headers for every page and API response of this service."""
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if "Cache-Control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
