"""The seed-only rules for ADMIN accounts as pure functions (design 5.4 and 5.5; ADR-0011 amendments; REQ-001 BR-64,
BR-65, AC-110, AC-114, AC-115, AC-117). The HTTP behaviour is covered in tests/api/test_admin_targets.py.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.accounts import is_seed_only_target, refuse_seed_admin_demotion, refuse_seed_only_changes
from app.errors import ApiError, ErrorCode
from app.repository import UserRecord

SEED_ID = "5e000000-0000-4000-8000-000000000001"
ADMIN_ID = "5e000000-0000-4000-8000-000000000002"
USER_ID = "5e000000-0000-4000-8000-000000000003"


def _user(**overrides: Any) -> UserRecord:
    values: dict[str, Any] = {
        "id": ADMIN_ID,
        "email": "ann@example.com",
        "password_hash": "stored-hash",
        "first_name": "Ann",
        "last_name": "Example",
        "date_of_birth": "1990-05-17",
        "phone_number": None,
        "role": "ADMIN",
        "account_status": "ACTIVE",
        "failed_login_attempts": 0,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "is_seed_admin": False,
    }
    values.update(overrides)
    return UserRecord(**values)


def _seed(**overrides: Any) -> UserRecord:
    return _user(id=SEED_ID, email="admin@gmail.com", first_name="Admin", is_seed_admin=True, **overrides)


@pytest.mark.ac("AC-110", "AC-111", "AC-112", "BR-29")
@pytest.mark.parametrize(
    ("acting", "target", "expected"),
    [
        (_seed(), _user(), False),  # the seed admin may act on another ADMIN
        (_user(id=ADMIN_ID), _seed(), True),  # a non-seed ADMIN may not act on the seed admin
        (_user(id=ADMIN_ID), _user(id=SEED_ID), True),  # a non-seed ADMIN may not act on another ADMIN
        (_user(id=ADMIN_ID), _user(id=USER_ID, role="USER"), False),  # a USER target is never covered
        (_user(id=ADMIN_ID), _user(id=ADMIN_ID), False),  # its own account is not an other ADMIN account
        (_user(id=USER_ID, role="USER"), _user(), False),  # a USER caller is not an ADMIN
    ],
    ids=["seed-acts", "non-seed-on-seed", "non-seed-on-admin", "user-target", "own-account", "user-caller"],
)
def test_seed_only_predicate(acting: UserRecord, target: UserRecord, expected: bool) -> None:
    assert is_seed_only_target(acting, target) is expected


@pytest.mark.ac("AC-117", "BR-65", "OI-27")
def test_equal_stored_values_are_not_a_change_for_a_non_seed_admin() -> None:
    target = _user(first_name="Admin", date_of_birth="1990-05-17")
    changes: dict[str, Any] = {
        "account_status": "ACTIVE",
        "role": "ADMIN",
        "first_name": "Admin",
        "phone_number": None,
        "date_of_birth": "1990-05-17",
    }
    assert refuse_seed_only_changes(_user(id=USER_ID), target, changes) == {}  # nothing is left to write


@pytest.mark.ac("AC-120", "OQ-106", "BR-65")
def test_an_e_mail_differing_only_in_ascii_letter_case_is_the_stored_value_for_a_non_seed_admin() -> None:
    target = _user(email="Ann@Example.com")
    assert refuse_seed_only_changes(_user(id=USER_ID), target, {"email": "ann@EXAMPLE.com"}) == {}


@pytest.mark.ac("AC-120", "OQ-106")
def test_non_ascii_letter_case_in_an_e_mail_is_a_different_stored_value() -> None:
    """The NOCASE rule folds ASCII letters only, so a changed non-ASCII letter is a differing value (403)."""
    target = _user(email="Änn@example.com")
    with pytest.raises(ApiError) as refused:
        refuse_seed_only_changes(_user(id=USER_ID), target, {"email": "änn@example.com"})
    assert refused.value.status == 403


@pytest.mark.ac("AC-120", "OQ-106")
def test_the_seed_admin_may_change_only_the_letter_case_of_an_e_mail() -> None:
    changes: dict[str, Any] = {"email": "ANN@EXAMPLE.COM"}
    assert refuse_seed_only_changes(_seed(), _user(email="ann@example.com"), changes) == changes


@pytest.mark.ac("AC-115", "AC-117", "BR-65")
@pytest.mark.parametrize(
    "changes",
    [
        {"account_status": "BLOCKED"},
        {"role": "USER"},
        {"first_name": "Bea"},
        {"email": "other@example.com"},
        {"phone_number": "+4915112345678"},
    ],
)
def test_a_differing_value_for_an_admin_target_is_403_for_a_non_seed_admin(changes: dict[str, Any]) -> None:
    with pytest.raises(ApiError) as refused:
        refuse_seed_only_changes(_user(id=USER_ID), _user(), changes)
    assert refused.value.status == 403
    assert refused.value.code is ErrorCode.ACCESS_DENIED


@pytest.mark.ac("AC-111", "AC-116", "BR-29")
def test_the_seed_admin_may_change_another_admin_in_every_field() -> None:
    changes: dict[str, Any] = {"account_status": "BLOCKED", "role": "USER", "last_name": "Changed"}
    refuse_seed_only_changes(_seed(), _user(), changes)  # no error; BR-54 is checked by the caller, not here


@pytest.mark.ac("BR-64", "AC-114")
@pytest.mark.parametrize(
    "acting", [_seed(), _user(id=ADMIN_ID), _user(id=USER_ID, role="USER")], ids=["seed", "admin", "user"]
)
def test_nobody_may_block_the_seed_admin(acting: UserRecord) -> None:
    with pytest.raises(ApiError) as refused:
        refuse_seed_only_changes(acting, _seed(), {"account_status": "BLOCKED"})
    assert refused.value.status == 403
    assert refused.value.code is ErrorCode.ACCESS_DENIED


@pytest.mark.ac("BR-64", "AC-114")
def test_the_seed_admin_status_may_be_set_to_active_by_the_seed_admin() -> None:
    refuse_seed_only_changes(_seed(), _seed(), {"account_status": "ACTIVE"})  # no error


@pytest.mark.ac("BR-71", "AC-126", "BR-53")
def test_the_seed_admin_cannot_lower_its_own_role_to_user() -> None:
    with pytest.raises(ApiError) as refused:
        refuse_seed_admin_demotion(_seed(), _seed(), {"role": "USER"})
    assert refused.value.status == 403
    assert refused.value.code is ErrorCode.ACCESS_DENIED


@pytest.mark.ac("BR-71", "AC-126", "OI-7")
def test_the_seed_admin_may_send_its_stored_role_again() -> None:
    refuse_seed_admin_demotion(_seed(), _seed(), {"role": "ADMIN"})  # no error: not a change


@pytest.mark.ac("BR-71", "BR-29")
def test_the_seed_admin_may_demote_another_admin() -> None:
    refuse_seed_admin_demotion(_seed(), _user(), {"role": "USER"})  # no error: another account


@pytest.mark.ac("BR-28", "AC-86")
def test_the_seed_only_refusal_does_not_cover_a_non_seed_admin_on_itself() -> None:
    refuse_seed_admin_demotion(_user(id=ADMIN_ID), _user(id=ADMIN_ID), {"role": "USER"})  # BR-28 refuses it instead
