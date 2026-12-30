"""Identities and placeholder test data for one harness process.

Emails use the reserved example.com domain, and names and passwords are placeholders, never real personal data.
The values of the test cases (for example Abcd1!xy and 1990-05-17) are used as written in the case files.
"""

from __future__ import annotations

import re
import secrets
import string
from typing import Final

# Seed admin account. The service fixes its email in code (REQ-001 BR-19). Read-only for every test.
SEED_ADMIN_EMAIL: Final = "admin@gmail.com"

# Test data from docs/qa/test-cases/REQ-001-user-management.md ("Abcd1!xy" is the default valid password).
DEFAULT_PASSWORD: Final = "Abcd1!xy"
ADULT_DATE_OF_BIRTH: Final = "1990-05-17"
DEFAULT_FIRST_NAME: Final = "Ann"
DEFAULT_LAST_NAME: Final = "Example"

# Unique per harness process (one process per pytest worker). Random, not time-based.
RUN_ID: Final = secrets.token_hex(4)

_SPECIAL: Final = "!@#$%^&*"
_POLICY: Final = re.compile(r"(?=.*[A-Za-z])(?=.*[0-9])(?=.*[^A-Za-z0-9\s]).{5,10}")


def unique_tag() -> str:
    """A tag unique within the run: 8 hex characters for the run, 8 random hex characters for the test."""
    return f"{RUN_ID}{secrets.token_hex(4)}"


def email_for(prefix: str, tag: str) -> str:
    """An email in the reserved domain, for example user.a.<tag>@example.com (case test data uses <RUN>)."""
    return f"{prefix}.{tag}@example.com"


def generate_seed_password() -> str:
    """A random seed admin password that meets the policy (5 to 10 characters, letter, digit, special)."""
    while True:
        letters = "".join(secrets.choice(string.ascii_letters) for _ in range(6))
        digits = secrets.choice(string.digits)
        special = secrets.choice(_SPECIAL)
        candidate = list(letters + digits + special)
        secrets.SystemRandom().shuffle(candidate)
        value = "".join(candidate)
        if _POLICY.fullmatch(value):
            return value
