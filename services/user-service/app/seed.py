"""Seeded admin account (BR-19, BR-20, BR-53; design section 6.1; ADR-0011 decision 8 and its sixth amendment).

The seed account is found by its internal flag (is_seed_admin), not by its e-mail, because any ADMIN may change an
e-mail (BR-29). The start-up check runs in the owner's order (design 6.1, step 3):
1. a holder of the seed e-mail whose role is not ADMIN refuses the start, with or without a flagged account;
2. a flagged account present: the start continues and reads no seed setting (an unflagged ADMIN holder is left
   unchanged, OI-35 owner answer, 2026-12-01);
3. no flagged account and an unflagged ADMIN holder of the seed e-mail: the start is refused (OI-29);
4. otherwise the seed account is created, only when no account holds the seed e-mail.

The seed settings are read, defaulted and checked only in step 4 of this order, after the decision is CREATE
(design 6.1, steps 4 and 5). A refusal or a start with a flagged account never reads them.
The same decision is taken again under the write lock before the insert (design 6.1, step 6).
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import date
from enum import Enum

from app.config import (
    DEV_SEED_ADMIN_PASSWORD,
    DEVELOPMENT_ENV,
    SEED_ADMIN_DATE_OF_BIRTH,
    SEED_ADMIN_EMAIL,
    SEED_ADMIN_FIRST_NAME,
    SEED_ADMIN_LAST_NAME,
    ConfigError,
    Settings,
)
from app.context import ServiceDeps
from app.errors import DetailCode, FieldIssue
from app.repository import UserRecord, find_seed_admin, find_user_by_email, insert_user
from app.util import new_id
from app.validation import check_password_policy, validate_date_of_birth, validate_person_name

logger = logging.getLogger("user_service.seed")

# Design 6.1, step 3 (revision 12; owner rules 1 and 2; OQ-107, OQ-112; AC-121): names only the SEED_ADMIN_PASSWORD
# setting, never its value. The seed e-mail is not printed.
SEED_EMAIL_HELD_MESSAGE = (
    "Refusing to start: the seed e-mail is held by an account that is not a flagged ADMIN account. "
    "SEED_ADMIN_PASSWORD is the seed setting; no value is shown. Correct the account data, then start again."
)


class SeedDecision(Enum):
    """Outcome of the start-up check (design 6.1, step 3)."""

    CREATE = "create"  # no flagged account and no holder of the seed e-mail: create the seed account
    CONTINUE = "continue"  # a flagged account exists: nothing is read, created, changed or flagged
    REFUSE = "refuse"  # the start is refused with SEED_EMAIL_HELD_MESSAGE


@dataclass(frozen=True)
class SeedInputs:
    """The checked seed values, used only when the seed account is created (design 6.1, steps 4 and 5)."""

    password: str
    first_name: str
    last_name: str
    date_of_birth: str  # ISO 8601 date (YYYY-MM-DD)


def decide_seed_action(conn: sqlite3.Connection) -> SeedDecision:
    """Apply the owner's start-up order (ADR-0011 sixth amendment, rules 1, 2 and 5). Read only."""
    holder = find_user_by_email(conn, SEED_ADMIN_EMAIL)
    if holder is not None and holder.role != "ADMIN":
        return SeedDecision.REFUSE  # rule 1: checked first, with or without a flagged account
    if find_seed_admin(conn) is not None:
        return SeedDecision.CONTINUE  # the flagged account is the seed admin; an unflagged ADMIN holder is unchanged
    if holder is not None:
        return SeedDecision.REFUSE  # rule 2 (OI-29): unflagged ADMIN holder and no flagged account
    return SeedDecision.CREATE


def _refusal() -> ConfigError:
    logger.error("Seed admin check refused the start; no account was changed")
    return ConfigError(SEED_EMAIL_HELD_MESSAGE)


def seed_admin_account(deps: ServiceDeps, settings: Settings) -> bool:
    """Create the seed admin when the start-up check allows it. Returns True when an account was created.

    An existing flagged account is never changed: its password, status, role, profile and e-mail stay as they are
    (BR-20, AC-21). A refusal raises ConfigError before any seed setting is read (exit code 2). When the account
    has to be created, a missing or invalid seed value also raises ConfigError, before anything is hashed or written.
    """
    with deps.db.read() as conn:
        decision = decide_seed_action(conn)
    if decision is SeedDecision.REFUSE:
        raise _refusal()
    if decision is SeedDecision.CONTINUE:
        return False
    inputs = seed_inputs(settings, deps.today())  # design 6.1, steps 4 and 5: only when creating
    password_hash = deps.hasher.hash_password(inputs.password)
    now = deps.now()
    admin = UserRecord(
        id=new_id(),
        email=SEED_ADMIN_EMAIL,
        password_hash=password_hash,
        first_name=inputs.first_name,
        last_name=inputs.last_name,
        date_of_birth=inputs.date_of_birth,
        phone_number=None,
        role="ADMIN",
        account_status="ACTIVE",
        failed_login_attempts=0,
        created_at=now,
        updated_at=now,
        is_seed_admin=True,  # the only place that sets the flag on insert (design 6.1, step 6)
    )
    with deps.db.write() as conn:
        # Checked again under the write lock, so two starts cannot both insert the seed account (rule 5).
        decision = decide_seed_action(conn)
        if decision is SeedDecision.REFUSE:
            raise _refusal()
        if decision is SeedDecision.CONTINUE:
            return False
        insert_user(conn, admin)
    logger.info("Seed admin account created")
    return True


def seed_inputs(settings: Settings, today: date) -> SeedInputs:
    """Read and check the seed values for a creation (design 6.1, steps 4 and 5). Raises ConfigError on a bad value.

    Error messages name the variable, never its value. `today` is the UTC date for the age rule (BR-44).
    """
    password = seed_password(settings)
    return SeedInputs(
        password=password,
        first_name=_seed_name(settings.seed_admin_first_name, "SEED_ADMIN_FIRST_NAME", SEED_ADMIN_FIRST_NAME),
        last_name=_seed_name(settings.seed_admin_last_name, "SEED_ADMIN_LAST_NAME", SEED_ADMIN_LAST_NAME),
        date_of_birth=_seed_date_of_birth(settings.seed_admin_date_of_birth, today),
    )


def seed_password(settings: Settings) -> str:
    """The seed password for a creation (design 6.1, steps 4 and 5; BR-19, BR-10, BR-11, AC-22).

    Order: SEED_ADMIN_PASSWORD when set, in every environment (it must pass the policy); otherwise the development
    default when APP_ENV is exactly "development"; otherwise refuse. An empty value counts as unset; a value of spaces
    only is a value and fails the policy.
    """
    configured = settings.seed_admin_password
    if configured:
        if not check_password_policy(configured):
            raise ConfigError("The seed admin password does not meet the password policy (BR-10, BR-11)")
        return configured
    if settings.app_env == DEVELOPMENT_ENV:
        return DEV_SEED_ADMIN_PASSWORD
    raise ConfigError(
        "SEED_ADMIN_PASSWORD is required to create the seed admin account unless APP_ENV is exactly 'development'"
    )


def _present(value: str | None) -> str | None:
    """The stripped value, or None when the variable is unset or blank."""
    if value is None or value.strip() == "":
        return None
    return value.strip()


def _seed_name(value: str | None, variable: str, default: str) -> str:
    """Seed admin first or last name (BR-1). Validated with the same rule as user names."""
    present = _present(value)
    if present is None:
        return default
    try:
        return validate_person_name(present, DetailCode.REQUIRED)
    except FieldIssue as issue:
        raise ConfigError(f"{variable} is invalid: {issue.message}") from issue


def _seed_date_of_birth(value: str | None, today: date) -> str:
    """Seed admin date of birth. Must be a valid date and satisfy the age rule on `today` (BR-1, BR-44)."""
    present = _present(value)
    if present is None:
        return SEED_ADMIN_DATE_OF_BIRTH
    try:
        return validate_date_of_birth(present, today).isoformat()
    except FieldIssue as issue:
        raise ConfigError(f"SEED_ADMIN_DATE_OF_BIRTH is invalid: {issue.message}") from issue
