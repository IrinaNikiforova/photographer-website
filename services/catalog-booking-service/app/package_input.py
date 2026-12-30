"""Package request parsing and rules (REQ-003 BR-2 to BR-6, BR-12, BR-13).

Parsing checks the shape and the range of each field. The merge step then applies the rules that depend on more
than one field (total duration, people range pair, discount against price). A create or an update is refused as
a whole: no partial package is stored.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, cast

from app.errors import DetailCode, FieldIssue, FieldProblem, invalid, validation_failed
from app.fields import MAX_INT, parse_int, parse_text
from app.models import PACKAGE_DRAFT, PACKAGE_PUBLISHED, Discount, PackageRecord
from app.money import FIXED_KIND, PERCENT_KIND, format_money, parse_money, parse_percent

NAME_MAX_LENGTH: Final = 128
DESCRIPTION_MAX_LENGTH: Final = 500
MAX_DURATION_MINUTES: Final = 60
_LINE_BREAK: Final = re.compile(r"[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
_NULLABLE_FIELDS: Final = frozenset({"discount", "peopleMin", "peopleMax"})
_CREATE_REQUIRED: Final = ("name", "description", "priceCad", "durationHours", "durationMinutes")
_UPDATABLE_FIELDS: Final = (
    "name",
    "description",
    "priceCad",
    "discount",
    "durationHours",
    "durationMinutes",
    "peopleMin",
    "peopleMax",
    "state",
)


@dataclass(frozen=True)
class PackageValues:
    """A complete, valid package: everything that is stored."""

    name: str
    description: str
    price_units: int
    discount: Discount | None
    duration_minutes: int
    people_min: int | None
    people_max: int | None
    state: str


def _name(raw: object) -> str:
    """Trim first, then check the length (BR-3). The raw-size guard in parse_text runs before trimming."""
    text = parse_text(raw, "name").strip()
    if not text:
        raise FieldProblem(FieldIssue("name", DetailCode.TOO_SHORT, "must not be empty after trimming"))
    if len(text) > NAME_MAX_LENGTH:
        raise FieldProblem(FieldIssue("name", DetailCode.TOO_LONG, f"must be at most {NAME_MAX_LENGTH} characters"))
    return text


def _description(raw: object) -> str:
    """Trim first, then check the length (BR-4). The raw-size guard in parse_text runs before trimming."""
    text = parse_text(raw, "description").strip()
    if not text:
        raise FieldProblem(FieldIssue("description", DetailCode.TOO_SHORT, "must not be empty after trimming"))
    if len(text) > DESCRIPTION_MAX_LENGTH:
        raise FieldProblem(
            FieldIssue("description", DetailCode.TOO_LONG, f"must be at most {DESCRIPTION_MAX_LENGTH} characters")
        )
    if _LINE_BREAK.search(text) is not None:
        raise invalid("description", "must be one line without line breaks")
    return text


def _price(raw: object) -> int:
    if not isinstance(raw, str):
        raise invalid("priceCad", 'must be a decimal string in CAD with up to 4 decimal places, for example "10.1234"')
    units = parse_money(raw)
    if units is None:
        raise invalid("priceCad", "must be a non-negative decimal string with up to 4 decimal places")
    return units


def _discount(raw: object) -> Discount:
    if not isinstance(raw, dict):
        raise invalid("discount", "must be an object with type and value")
    if "type" not in raw:
        raise FieldProblem(FieldIssue("discount.type", DetailCode.REQUIRED, "is required"))
    if "value" not in raw:
        raise FieldProblem(FieldIssue("discount.value", DetailCode.REQUIRED, "is required"))
    kind = raw["type"]
    if kind not in (PERCENT_KIND, FIXED_KIND):
        raise invalid("discount.type", "must be PERCENT or FIXED")
    value = raw["value"]
    if not isinstance(value, str):
        raise invalid("discount.value", "must be a string")
    if kind == PERCENT_KIND:
        percent = parse_percent(value)
        if percent is None:
            raise invalid("discount.value", "must be a whole number from 0 to 100")
        return Discount(kind=PERCENT_KIND, value=percent)
    units = parse_money(value)
    if units is None:
        raise invalid("discount.value", "must be a non-negative decimal amount with up to 4 decimal places")
    return Discount(kind=FIXED_KIND, value=units)


def _people(field: str) -> Callable[[object], int]:
    def parse(raw: object) -> int:
        return parse_int(raw, field, 0, MAX_INT)

    return parse


def _state(raw: object) -> str:
    if raw not in (PACKAGE_DRAFT, PACKAGE_PUBLISHED):
        raise invalid("state", "must be DRAFT or PUBLISHED")
    return str(raw)


_PARSERS: Final[dict[str, Callable[[object], object]]] = {
    "name": _name,
    "description": _description,
    "priceCad": _price,
    "discount": _discount,
    "durationHours": lambda raw: parse_int(raw, "durationHours", 0, 1),
    "durationMinutes": lambda raw: parse_int(raw, "durationMinutes", 0, 59),
    "peopleMin": _people("peopleMin"),
    "peopleMax": _people("peopleMax"),
    "state": _state,
}


def _parse_fields(body: dict[str, object]) -> tuple[dict[str, object], list[FieldIssue]]:
    """Parse each known field that is present. Unknown fields are ignored (overview 3.2)."""
    parsed: dict[str, object] = {}
    issues: list[FieldIssue] = []
    for key, parser in _PARSERS.items():
        if key not in body:
            continue
        raw = body[key]
        if raw is None:
            if key in _NULLABLE_FIELDS:
                parsed[key] = None
            else:
                issues.append(FieldIssue(key, DetailCode.INVALID, "must not be null"))
            continue
        try:
            parsed[key] = parser(raw)
        except FieldProblem as problem:
            issues.append(problem.issue)
    return parsed, issues


def create_values(body: dict[str, object]) -> PackageValues:
    """Values for a new package: required fields must be present; defaults apply to the rest (BR-5, BR-19)."""
    parsed, issues = _parse_fields(body)
    for key in _CREATE_REQUIRED:
        if key not in body:
            issues.append(FieldIssue(key, DetailCode.REQUIRED, "is required"))
    if issues:
        raise validation_failed(issues)
    defaults: dict[str, object] = {"discount": None, "peopleMin": None, "peopleMax": None, "state": PACKAGE_DRAFT}
    return _finalize({**defaults, **parsed})


def update_values(current: PackageRecord, body: dict[str, object]) -> PackageValues:
    """Values after a partial update: the stored values, overlaid with the parsed fields, then checked as a whole."""
    if not any(key in body for key in _UPDATABLE_FIELDS):
        raise validation_failed(
            [FieldIssue("body", DetailCode.NO_UPDATABLE_FIELD, "At least one updatable field is required.")]
        )
    parsed, issues = _parse_fields(body)
    if issues:
        raise validation_failed(issues)
    stored: dict[str, object] = {
        "name": current.name,
        "description": current.description,
        "priceCad": current.price_units,
        "discount": current.discount,
        "durationHours": current.duration_minutes // 60,
        "durationMinutes": current.duration_minutes % 60,
        "peopleMin": current.people_min,
        "peopleMax": current.people_max,
        "state": current.state,
    }
    return _finalize({**stored, **parsed})


def _finalize(merged: dict[str, object]) -> PackageValues:
    """Rules across fields, applied to the complete package (AC-10, AC-15, AC-17, BR-12)."""
    issues: list[FieldIssue] = []
    name = cast(str, merged["name"])
    description = cast(str, merged["description"])
    price_units = cast(int, merged["priceCad"])
    discount = cast("Discount | None", merged["discount"])
    hours = cast(int, merged["durationHours"])
    minutes = cast(int, merged["durationMinutes"])
    people_min = cast("int | None", merged["peopleMin"])
    people_max = cast("int | None", merged["peopleMax"])
    state = cast(str, merged["state"])

    duration = hours * 60 + minutes
    if duration < 1 or duration > MAX_DURATION_MINUTES:
        issues.append(FieldIssue("durationMinutes", DetailCode.INVALID, "total duration must be 1 to 60 minutes"))
    if (people_min is None) != (people_max is None):
        missing = "peopleMax" if people_min is not None else "peopleMin"
        issues.append(FieldIssue(missing, DetailCode.REQUIRED, "peopleMin and peopleMax are both required, or neither"))
    elif people_min is not None and people_max is not None and people_min > people_max:
        issues.append(FieldIssue("peopleMin", DetailCode.INVALID, "must not be greater than peopleMax"))
    if discount is not None and discount.kind == FIXED_KIND and discount.value > price_units:
        issues.append(FieldIssue("discount.value", DetailCode.INVALID, "must not be greater than the price"))
    if issues:
        raise validation_failed(issues)
    return PackageValues(
        name=name,
        description=description,
        price_units=price_units,
        discount=discount,
        duration_minutes=duration,
        people_min=people_min,
        people_max=people_max,
        state=state,
    )


def discount_value_text(discount: Discount) -> str:
    """The discount value as the contract shows it: a whole percent, or a CAD amount."""
    if discount.kind == PERCENT_KIND:
        return str(discount.value)
    return format_money(discount.value)
