"""Account use cases: create, read, update and password change (REQ-001; design section 5)."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

from app.config import SEED_ADMIN_EMAIL
from app.context import ServiceDeps, unwrap
from app.errors import ApiError, DetailCode, ErrorCode, FieldError, FieldErrorCollector, validation_failed
from app.repository import (
    DuplicateEmailError,
    UserRecord,
    count_other_active_admins,
    delete_user,
    find_user_by_id,
    insert_user,
    replace_user_profile,
    update_password_hash,
)
from app.sessions import auth_failed
from app.util import canonical_user_id, new_id, parse_json_object
from app.validation import (
    validate_account_status,
    validate_date_of_birth,
    validate_email,
    validate_password,
    validate_person_name,
    validate_phone_number,
    validate_role,
)

logger = logging.getLogger("user_service.accounts")

ADMIN = "ADMIN"
USER = "USER"
UPDATABLE_FIELDS = frozenset(
    {
        "firstName",
        "lastName",
        "phoneNumber",
        "email",
        "dateOfBirth",
        "role",
        "accountStatus",
    }
)
PRIVILEGED_FIELDS = ("role", "accountStatus")
NON_CLEARABLE_UPDATE_FIELDS = frozenset({"firstName", "lastName", "email", "dateOfBirth"})


def forbidden() -> ApiError:
    return ApiError(403, ErrorCode.ACCESS_DENIED, "You are not allowed to perform this action.")


def user_not_found() -> ApiError:
    return ApiError(404, ErrorCode.USER_NOT_FOUND, "User not found.")


def email_taken() -> ApiError:
    return ApiError(409, ErrorCode.EMAIL_ALREADY_REGISTERED, "This email is already registered.")


def is_seed_email(email: str) -> bool:
    """True for the seed e-mail (REQ-001 BR-68 to BR-70). The value is trimmed by the caller; the comparison ignores
    ASCII letter case only, so `admin@gmail.co` and `xadmin@gmail.com` are ordinary addresses.
    """
    return _ascii_casefold(email) == SEED_ADMIN_EMAIL


def refuse_seed_email_change(current: UserRecord, changes: dict[str, Any]) -> dict[str, Any]:
    """Seed e-mail rule for PATCH, inside the write transaction (design 5.4; REQ-001 BR-70, AC-125).

    An e-mail change to the seed e-mail gets 409 EMAIL_ALREADY_REGISTERED, whether or not an account holds it, and
    nothing is applied. An e-mail equal to the stored one (ignoring ASCII letter case) is not a change: it is removed
    from the changes, so the stored value stays as it is and the other fields of the request still apply.
    Returns the changes that remain to be written.
    """
    supplied = changes.get("email")
    if not isinstance(supplied, str) or not is_seed_email(supplied):
        return changes
    if _same_stored_value("email", current.email, supplied):
        return {name: value for name, value in changes.items() if name != "email"}
    logger.info("E-mail change refused: the e-mail is reserved for the seed admin account")
    raise email_taken()


def require_active_admin_caller(conn: sqlite3.Connection, caller_id: str) -> UserRecord:
    """The shared admin-write check (design 5.4, steps 1 to 3; BR-66, AC-118). Returns the caller as stored now.

    Call it inside the write transaction of every write by an ADMIN caller, before any other business rule. The
    caller is re-read by ID, so a block or demotion made by another request after the caller was authenticated is
    seen. A caller that is missing or BLOCKED gets 401 AUTHENTICATION_FAILED while another ACTIVE ADMIN exists, and
    403 ACCESS_DENIED when none exists (the last-admin rule, BR-54). A caller whose role is no longer ADMIN gets 403,
    as for any USER caller (design section 2.2, step 3). Nothing is written by the caller of this function when it
    raises. Only IDs are logged.
    """
    stored = find_user_by_id(conn, caller_id)
    if stored is None:
        logger.info("Admin write refused: calling account %s no longer exists", caller_id)
        raise auth_failed()
    if not stored.is_active:
        if count_other_active_admins(conn, caller_id) > 0:
            logger.info("Admin write refused: calling ADMIN %s is no longer ACTIVE", caller_id)
            raise auth_failed()
        logger.info("Admin write refused: calling ADMIN %s is no longer ACTIVE; no other ACTIVE ADMIN", caller_id)
        raise forbidden()  # BR-54: the last-admin rule
    if stored.role != ADMIN:
        logger.info("Admin write refused: calling user %s is no longer an ADMIN", caller_id)
        raise forbidden()
    return stored


def is_seed_only_target(acting: UserRecord, target: UserRecord) -> bool:
    """The one predicate for the seed-only rules on an ADMIN account (design 5.4 and 5.5; ADR-0011 amendments).

    True when the acting ADMIN may not change or delete the target ADMIN account: the target is an ADMIN, it is not
    the acting account, and the acting account is not the seed admin. Used by PATCH, PUT password and DELETE. A
    USER target is never covered (BR-29, AC-112).
    """
    return acting.role == ADMIN and target.role == ADMIN and target.id != acting.id and not acting.is_seed_admin


def refuse_seed_only_changes(acting: UserRecord, target: UserRecord, changes: dict[str, Any]) -> dict[str, Any]:
    """Seed-only rules for an ADMIN target, inside the write transaction (design 5.4; ADR-0011 amendments).

    1. The seed admin (is_seed_admin = 1) cannot be blocked, by any caller, the seed admin included (BR-64, AC-114).
    2. For an ADMIN target that the acting ADMIN may not act on (is_seed_only_target), every supplied field whose
       value differs from the stored value is refused with 403 (BR-65, AC-115, AC-117, AC-120). A value equal to the
       stored one is not a change. For an e-mail the comparison ignores ASCII letter case (owner answer OQ-106).
       The forced password reset uses the same predicate in change_password.
    Raises ACCESS_DENIED before any write, so nothing in the request is applied. Returns the changes that remain to
    be written: none for the restricted case, because every supplied value equals the stored one.
    """
    if target.is_seed_admin and changes.get("account_status") == "BLOCKED":
        raise forbidden()
    if not is_seed_only_target(acting, target):
        return changes
    for column, value in changes.items():
        if not _same_stored_value(column, getattr(target, column), value):
            raise forbidden()
    return {}


def refuse_seed_admin_demotion(acting: UserRecord, target: UserRecord, body: dict[str, Any]) -> None:
    """The seed admin cannot lower its own role to USER (REQ-001 BR-71, AC-126; BR-53 rule 1; BR-28).

    Inside the write transaction, after the shared admin-write check and before the last-admin count. The seed admin
    is identified by its stored flag (`is_seed_admin`), never by its e-mail, so the refusal applies whatever e-mail
    the account holds. Raises ACCESS_DENIED before any write; nothing in the request is applied. A role equal to the
    stored one is not a demotion and is not refused here. Other ADMINs are refused by BR-28 before this point.
    """
    if not (target.is_seed_admin and acting.id == target.id):
        return
    if body.get("role") == USER:
        logger.info("Self-demotion refused: the seed admin cannot lower its own role")
        raise forbidden()


def _same_stored_value(column: str, stored: object, supplied: object) -> bool:
    """Equal stored value. An e-mail is compared with ASCII letter case ignored, as the NOCASE index does."""
    if column == "email" and isinstance(stored, str) and isinstance(supplied, str):
        return _ascii_casefold(stored) == _ascii_casefold(supplied)
    return stored == supplied


def _ascii_casefold(text: str) -> str:
    """Lower-case the ASCII letters only, the same letter-case rule as SQLite's NOCASE collation."""
    return "".join(char.lower() if "A" <= char <= "Z" else char for char in text)


def self_delete_refused() -> ApiError:
    """An ADMIN cannot delete their own account (BR-53, AC-113): 400 VALIDATION_FAILED, detail VALUE_NOT_ALLOWED."""
    return validation_failed(
        [FieldError("userId", DetailCode.VALUE_NOT_ALLOWED, "An ADMIN cannot delete their own account.")]
    )


def _mandatory[T](
    errors: FieldErrorCollector,
    body: dict[str, Any],
    name: str,
    validator: Callable[..., T],
    *args: object,
) -> T | None:
    """Validate a mandatory create field. Absent or null is REQUIRED (BR-1)."""
    if body.get(name) is None:
        errors.add(name, DetailCode.REQUIRED, f"{name} is required.")
        return None
    return errors.check(name, validator, body[name], *args)


class AccountService:
    def __init__(self, deps: ServiceDeps) -> None:
        self._deps = deps

    # ----- create (BR-14 to BR-18, BR-37 to BR-39, BR-41) -----

    def create_user(self, caller: UserRecord | None, raw_body: bytes) -> UserRecord:
        """Self-registration when caller is None; admin creation when caller is an ADMIN."""
        if caller is not None and caller.role != ADMIN:
            raise forbidden()
        body = parse_json_object(raw_body)
        if caller is None and body.get("role") == ADMIN:
            # Conflict AC-8 / AC-15 resolved here as 401 (design OI-1). Never silently downgraded.
            raise ApiError(401, ErrorCode.AUTHENTICATION_REQUIRED, "Authentication is required.")
        draft = self._validate_create(body)
        if caller is None and is_seed_email(draft["email"]):
            # Owner decision, 2026-12-01: self-registration with the seed e-mail is refused with 409, whether or not
            # an account holds it, and nothing is stored. Checked before hashing (REQ-001 BR-68, AC-123).
            logger.info("Self-registration refused: the e-mail is reserved for the seed admin account")
            raise email_taken()
        password_hash = self._deps.hasher.hash_password(draft["password"])
        now = self._deps.now()
        user = UserRecord(
            id=new_id(),
            email=draft["email"],
            password_hash=password_hash,
            first_name=draft["firstName"],
            last_name=draft["lastName"],
            date_of_birth=draft["dateOfBirth"],
            phone_number=draft["phoneNumber"],
            role=draft["role"],
            account_status="ACTIVE",  # BR-4; system-set, client value ignored (BR-3, BR-15)
            failed_login_attempts=0,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._deps.db.write() as conn:
                if caller is not None:
                    require_active_admin_caller(conn, caller.id)
                    if is_seed_email(user.email):
                        # REQ-001 BR-69, AC-124: admin creation with the seed e-mail gets 409 whether or not an account
                        # holds it. Checked after the shared admin-write check and before the insert.
                        logger.info("Admin creation refused: the e-mail is reserved for the seed admin account")
                        raise email_taken()
                insert_user(conn, user)
        except DuplicateEmailError as exc:
            if caller is not None:
                raise email_taken() from exc  # ADMIN creation keeps 409 (ADR-0010 decision 3, AC-93)
            # Self-registration: the success response, with an id that is not stored and no row written (AC-7, AC-58).
            logger.info("Self-registration answered as success; the e-mail is already in use, no account stored")
            return replace(user, id=new_id())
        logger.info("Created user %s with role %s", user.id, user.role)
        return user

    def _validate_create(self, body: dict[str, Any]) -> dict[str, Any]:
        errors = FieldErrorCollector()
        today = self._deps.today()
        values: dict[str, Any] = {
            "email": _mandatory(errors, body, "email", validate_email),
            "password": _mandatory(errors, body, "password", validate_password),
            "dateOfBirth": _mandatory(errors, body, "dateOfBirth", validate_date_of_birth, today),
            "firstName": _mandatory(errors, body, "firstName", validate_person_name, DetailCode.REQUIRED),
            "lastName": _mandatory(errors, body, "lastName", validate_person_name, DetailCode.REQUIRED),
            "phoneNumber": errors.check("phoneNumber", validate_phone_number, body.get("phoneNumber")),
            "role": USER,
        }
        if "role" in body:
            values["role"] = errors.check("role", validate_role, body["role"])
        errors.raise_if_any()
        values["dateOfBirth"] = unwrap(values["dateOfBirth"]).isoformat()
        return values

    # ----- read (BR-21 to BR-25, BR-40) -----

    def get_user(self, caller: UserRecord, raw_user_id: str) -> UserRecord:
        """A USER reads only their own record (403 otherwise). An ADMIN reads any. A malformed ID is 404 for all."""
        target_id = _require_user_id(raw_user_id)
        if caller.role != ADMIN:
            if target_id != caller.id:
                raise forbidden()
            return caller
        with self._deps.db.read() as conn:
            user = find_user_by_id(conn, target_id)
        if user is None:
            raise user_not_found()
        return user

    # ----- update (BR-26 to BR-33, BR-44, BR-45) -----

    def update_user(self, caller: UserRecord, raw_user_id: str, raw_body: bytes) -> UserRecord:
        """Partial update. Parsing and validation run before the write lock; the write re-reads the target.

        Results, in order: 404 for a missing or malformed target (design 2.2), 400 for body errors, 403 for a
        privileged change by a non-admin, then inside the write transaction (design 5.4): the shared admin-write
        check for an ADMIN caller (401 or 403 when the caller is no longer ACTIVE), the seed-only rules for an ADMIN
        target (403), and the last-admin guard for block and demotion (403, BR-54).
        """
        target_id = _require_user_id(raw_user_id)
        is_self = target_id == caller.id
        if caller.role != ADMIN and not is_self:
            raise forbidden()
        admin_write = caller.role == ADMIN and not is_self
        snapshot = self._stored_record(target_id)  # read outside the write lock: 404 before the body is parsed
        body = parse_json_object(raw_body)
        self._reject_privileged_changes(body, snapshot, admin_write)
        if not UPDATABLE_FIELDS.intersection(body):
            raise ApiError(
                400,
                ErrorCode.VALIDATION_FAILED,
                "The request is not valid.",
                [
                    FieldError(
                        "body",
                        DetailCode.NO_UPDATABLE_FIELD,
                        "No updatable field was supplied.",
                    )
                ],
            )
        changes = self._validate_update(body, admin_write, self._deps.today())
        now = self._deps.now()
        try:
            with self._deps.db.write() as conn:
                acting = self._acting_caller(conn, caller)  # shared admin-write check, first (design 5.4)
                current = self._load_for_update(conn, target_id)  # the stored row may have changed since the read
                self._reject_privileged_changes(body, current, admin_write)
                to_write = refuse_seed_only_changes(acting, current, changes)  # design 5.4: seed-only rules first
                refuse_seed_admin_demotion(acting, current, body)  # REQ-001 BR-71, AC-126 (403, nothing applied)
                to_write = refuse_seed_email_change(current, to_write)  # REQ-001 BR-70, AC-125 (409 or no change)
                self._guard_last_active_admin(conn, current, to_write)
                updated = current
                if to_write:  # an equal-value request for an ADMIN target writes nothing and answers 200 (AC-117)
                    updated = self._merge(current, to_write, now)
                    # A lock is a status change only; no token row is deleted (ADR-0016).
                    replace_user_profile(conn, updated)
        except DuplicateEmailError:
            # ADR-0010 decision 2: the whole request changes nothing (the transaction is rolled back).
            # The answer is the stored record, as on success, so the caller learns nothing about other accounts.
            logger.info("E-mail change answered with the stored record; the e-mail is already in use")
            return self._stored_record(target_id)
        logger.info("Updated user %s", updated.id)
        return updated

    def _stored_record(self, target_id: str) -> UserRecord:
        with self._deps.db.read() as conn:
            stored = find_user_by_id(conn, target_id)
        if stored is None:
            raise user_not_found()
        return stored

    @staticmethod
    def _guard_last_active_admin(conn: sqlite3.Connection, current: UserRecord, changes: dict[str, Any]) -> None:
        """BR-54, AC-85: an ACTIVE ADMIN cannot be blocked or demoted while no other ACTIVE ADMIN is counted.

        Runs inside the write transaction (BEGIN IMMEDIATE), before any write. The count excludes the target and
        includes the caller, as in design section 5.4 and OI-22 (confirmed by the owner): the refusal therefore
        happens when the caller's own status has changed by save time.
        """
        if current.role != ADMIN or current.account_status != "ACTIVE":
            return
        demoted = changes.get("role", current.role) != ADMIN
        blocked = changes.get("account_status", current.account_status) == "BLOCKED"
        if not (demoted or blocked):
            return
        if count_other_active_admins(conn, current.id) == 0:
            raise forbidden()

    @staticmethod
    def _acting_caller(conn: sqlite3.Connection, caller: UserRecord) -> UserRecord:
        """The caller as stored inside the write lock. An ADMIN caller passes the shared admin-write check first."""
        if caller.role != ADMIN:
            return caller
        return require_active_admin_caller(conn, caller.id)

    def _load_for_update(self, conn: sqlite3.Connection, target_id: str) -> UserRecord:
        current = find_user_by_id(conn, target_id)
        if current is None:
            raise user_not_found()
        return current

    @staticmethod
    def _reject_privileged_changes(body: dict[str, Any], current: UserRecord, may_change: bool) -> None:
        """Only an ADMIN changing another user may change role or status (BR-28, BR-29, design OI-6, OI-7)."""
        if may_change:
            return
        current_values = {"role": current.role, "accountStatus": current.account_status}
        for name in PRIVILEGED_FIELDS:
            if name in body and body[name] != current_values[name]:
                raise forbidden()

    @staticmethod
    def _validate_update(body: dict[str, Any], may_change_privileged: bool, today: date) -> dict[str, Any]:
        """Validate supplied fields and return the column values to change (BR-31, BR-32)."""
        errors = FieldErrorCollector()
        changes: dict[str, Any] = {}
        if "firstName" in body:
            changes["first_name"] = _update_value(
                errors, body, "firstName", validate_person_name, DetailCode.CANNOT_BE_CLEARED
            )
        if "lastName" in body:
            changes["last_name"] = _update_value(
                errors, body, "lastName", validate_person_name, DetailCode.CANNOT_BE_CLEARED
            )
        if "phoneNumber" in body:
            changes["phone_number"] = errors.check("phoneNumber", validate_phone_number, body["phoneNumber"])
        if "email" in body:
            changes["email"] = _update_value(errors, body, "email", validate_email)
        if "dateOfBirth" in body:
            birth = _update_value(errors, body, "dateOfBirth", validate_date_of_birth, today)
            changes["date_of_birth"] = birth.isoformat() if birth is not None else None
        if may_change_privileged and "role" in body:
            changes["role"] = errors.check("role", validate_role, body["role"])
        if may_change_privileged and "accountStatus" in body:
            changes["account_status"] = errors.check("accountStatus", validate_account_status, body["accountStatus"])
        errors.raise_if_any()
        return changes

    @staticmethod
    def _merge(current: UserRecord, changes: dict[str, Any], now: str) -> UserRecord:
        counter = current.failed_login_attempts
        if current.account_status == "BLOCKED" and changes.get("account_status") == "ACTIVE":
            counter = 0  # unblock resets the counter (design 5.4, OI-9)
        return replace(current, **changes, failed_login_attempts=counter, updated_at=now)

    # ----- delete (BR-53, BR-54; ADR-0011; design 5.9) -----

    def delete_user(self, caller: UserRecord, raw_user_id: str) -> str:
        """Hard delete by an ADMIN. Returns the deleted ID. Check order follows design 5.9.

        Malformed ID (404) and USER caller (403) are checked first. Inside one write transaction, the shared
        admin-write check runs first (401 or 403 for a caller no longer ACTIVE), then the target is re-read: unknown
        (404), own account (400 VALUE_NOT_ALLOWED on userId), and an ADMIN target when the caller is not the seed
        admin (403). The last-admin count (BR-54) does not apply to deletion (owner decision 2026-12-01).
        """
        target_id = _require_user_id(raw_user_id)
        if caller.role != ADMIN:
            raise forbidden()
        with self._deps.db.write() as conn:
            acting = require_active_admin_caller(conn, caller.id)
            target = find_user_by_id(conn, target_id)
            if target is None:
                raise user_not_found()
            if target.id == acting.id:
                raise self_delete_refused()  # BR-53, AC-113 (owner decision 5, 2026-12-01)
            if target.role == ADMIN and not acting.is_seed_admin:
                raise forbidden()  # ADR-0011 amendment: only the seed admin deletes an ADMIN account (AC-107, AC-108)
            delete_user(conn, target_id)
        logger.info("Deleted user %s", target_id)
        return target_id

    # ----- password change (BR-8, BR-9, BR-12, BR-43; design 5.5) -----

    def change_password(self, caller: UserRecord, raw_user_id: str, raw_body: bytes) -> UserRecord:
        """Change a password (BR-43, AC-53, AC-54). No token is revoked (ADR-0016).

        A user's own change and an ADMIN reset of another user both write only the password hash. Tokens issued
        before the change, including the presented one, stay valid until their own expiry.
        """
        target_id = _require_user_id(raw_user_id)
        if caller.role != ADMIN and target_id != caller.id:
            raise forbidden()
        target = self._load_password_target(caller, target_id)
        body = parse_json_object(raw_body)
        errors = FieldErrorCollector()
        new_password = _mandatory(errors, body, "newPassword", validate_password)
        errors.raise_if_any()
        password_hash = self._deps.hasher.hash_password(unwrap(new_password))
        now = self._deps.now()
        with self._deps.db.write() as conn:
            acting = self._acting_caller(conn, caller)  # shared admin-write check, first (design 5.4)
            stored_target = find_user_by_id(conn, target.id)
            if stored_target is None:
                raise user_not_found()
            if is_seed_only_target(acting, stored_target):
                raise forbidden()  # design 5.5: a forced reset of another ADMIN account is seed-only (AC-115, AC-116)
            if update_password_hash(conn, target.id, password_hash, now) != 1:
                raise user_not_found()
            updated = find_user_by_id(conn, target.id)
        if updated is None:
            raise user_not_found()
        logger.info("Password changed for user %s", updated.id)
        return updated

    def _load_password_target(self, caller: UserRecord, target_id: str) -> UserRecord:
        if caller.role != ADMIN:
            return caller
        with self._deps.db.read() as conn:
            user = find_user_by_id(conn, target_id)
        if user is None:
            raise user_not_found()
        return user


def _require_user_id(raw_user_id: str) -> str:
    """A malformed user ID is an unknown user for every role, checked before the ownership rule (design 5.8)."""
    target_id = canonical_user_id(raw_user_id)
    if target_id is None:
        raise user_not_found()
    return target_id


def _update_value[T](
    errors: FieldErrorCollector,
    body: dict[str, Any],
    name: str,
    validator: Callable[..., T],
    *args: object,
) -> T | None:
    """Validate a supplied update value. Null is CANNOT_BE_CLEARED for mandatory fields (AC-39)."""
    value = body[name]
    if value is None and name in NON_CLEARABLE_UPDATE_FIELDS:
        errors.add(name, DetailCode.CANNOT_BE_CLEARED, f"{name} cannot be cleared.")
        return None
    return errors.check(name, validator, value, *args)
