"""The request ID of the request being handled, visible to code that has no Flask context (app/upstream.py).

The ID is echoed to the API calls as X-Request-ID, so one request can be followed through the logs of the services.
"""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar
from typing import Final

REQUEST_ID_PATTERN: Final = re.compile(r"[A-Za-z0-9._-]{1,128}")
_request_id: ContextVar[str] = ContextVar("request_id", default="")


def request_id_for(client_value: str | None) -> str:
    """Echo a well-formed client X-Request-ID, otherwise generate one (overview 3.5)."""
    if client_value is not None and REQUEST_ID_PATTERN.fullmatch(client_value):
        return client_value
    return str(uuid.uuid4())


def set_current_request_id(request_id: str) -> None:
    _request_id.set(request_id)


def current_request_id() -> str:
    """The request ID set for this request, or a generated one when no request is in progress."""
    value = _request_id.get()
    return value if value else str(uuid.uuid4())
