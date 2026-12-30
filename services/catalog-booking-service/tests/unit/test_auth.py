"""Unit tests for the caller value used by the authorization checks (ADR-0003; REQ-003 BR-9)."""

from __future__ import annotations

from app.auth import Caller


def test_caller_repr_does_not_show_the_raw_authorization_value() -> None:
    caller = Caller(user_id="7c1d0c4e-1111-4222-8333-944455556666", role="USER", authorization="Bearer tok-secret-123")
    assert "tok-secret-123" not in repr(caller)
    assert caller.authorization == "Bearer tok-secret-123"  # the value is still available for the forwarded call
