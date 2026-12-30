"""Request body validation for the photo endpoints (photo-service design 5.1, 5.2, 5.3; OpenAPI request schemas).

Every invalid field of one request is reported together in error.details. Unknown fields are ignored (overview 3.2).
The file content itself is checked later, in app.media, because that check needs the decoded bytes.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from app.errors import ApiError, DetailCode, ErrorCode, FieldError, FieldErrorCollector, FieldIssue
from app.util import canonical_uuid

NAME_MAX_LENGTH: Final = 128


@dataclass(frozen=True)
class CreateInput:
    name: str
    content_base64: str
    selected_user_id: str | None


@dataclass(frozen=True)
class ReplaceInput:
    content_base64: str
    name: str | None


@dataclass(frozen=True)
class UpdateInput:
    name: str | None
    selection_given: bool
    selected_user_id: str | None


def _require_utf8_text(value: str, message: str) -> None:
    """Refuse a string that cannot be encoded to UTF-8, such as a lone surrogate from a JSON "\\ud800" escape.

    Such a string would pass the other checks and then fail at the SQLite insert, so it is refused here as INVALID.
    """
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise FieldIssue(DetailCode.INVALID, message) from error


def _refuse_control_characters(value: str, message: str) -> None:
    """Refuse a string containing a control character: U+0000 to U+001F or U+007F (owner decision, 2026-12-14).

    Tab, newline and carriage return are control characters too, so they are refused as well.
    """
    if any(ord(char) <= 0x1F or ord(char) == 0x7F for char in value):
        raise FieldIssue(DetailCode.INVALID, message)


def _trim_spaces(value: str) -> str:
    """Remove leading and trailing ordinary spaces (U+0020) only (owner decision BR-22 (m), 2026-12-15).

    Other Unicode whitespace, such as no-break space U+00A0 or ideographic space U+3000, is kept.
    """
    return value.strip(" ")


def _clean_name(value: object) -> str:
    """The checks shared by every name rule: a string, valid UTF-8 text without control characters, spaces trimmed.

    A tab is refused because it is a control character (U+0009). The trim removes only U+0020 spaces, so it never
    removes a tab. The result may be empty; each caller decides what an empty name means for its operation.
    """
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "The name must be a string.")
    _require_utf8_text(value, "The name must be valid Unicode text.")
    _refuse_control_characters(value, "The name must not contain control characters.")
    return _trim_spaces(value)


def validate_name(value: object) -> str:
    """A photo name on upload and replacement: a string, valid UTF-8 text without control characters, trimmed,
    required, and truncated to 128 characters (BR-22; AC-23, AC-26).

    An empty name after trimming is REQUIRED on name. A name longer than 128 characters is not refused: it is cut to
    its first 128 characters after trimming.
    """
    trimmed = _clean_name(value)
    if not trimmed:
        raise FieldIssue(DetailCode.REQUIRED, "The name is required.")
    return trimmed[:NAME_MAX_LENGTH]


def validate_update_name(value: object) -> str:
    """A photo name on PATCH: the same rules as validate_name, except that an empty name after trimming is INVALID
    on name (owner decision, 2026-12-15). A null name is refused as INVALID by the type check.
    """
    trimmed = _clean_name(value)
    if not trimmed:
        raise FieldIssue(DetailCode.INVALID, "The name must not be empty.")
    return trimmed[:NAME_MAX_LENGTH]


def validate_file_name(value: object) -> str:
    """The client's file name as sent in fileName, used when name is absent.

    Its type, UTF-8 encodability and absence of control characters are checked here. A blank value is not refused
    here: with no name, it is reported as REQUIRED on name (AC-23).
    """
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "The file name must be a string.")
    _require_utf8_text(value, "The file name must be valid Unicode text.")
    _refuse_control_characters(value, "The file name must not contain control characters.")
    return value


def validate_present_file_name(value: object) -> str:
    """fileName when name is also sent: it is refused if invalid, even though name is valid (BR-22, OpenAPI fileName).

    Invalid means not a string, or empty after trimming.
    """
    file_name = validate_file_name(value)
    if not _trim_spaces(file_name):
        raise FieldIssue(DetailCode.INVALID, "The file name must not be empty.")
    return file_name


def base_file_name(file_name: str) -> str:
    """The last path segment of a client file name. Both "/" and "\\" separate segments (BR-22).

    "dir.v2/photo.jpg" gives "photo.jpg"; "C:\\photos.v2\\beach.png" gives "beach.png".
    A name with no separator is unchanged.
    """
    return file_name.replace("\\", "/").rsplit("/", 1)[-1]


def strip_extension(file_name: str) -> str:
    """The file name without its extension: the part from the last dot onwards, including the dot, is removed (BR-22).

    A name with no dot is returned unchanged. Only the base name (no directory part) is expected here.
    """
    dot = file_name.rfind(".")
    return file_name if dot < 0 else file_name[:dot]


def name_from_file_name(file_name: str) -> str:
    """The photo name from fileName: the base name without its extension, before trimming and truncation (BR-22)."""
    return strip_extension(base_file_name(file_name))


def validate_content(value: object) -> str:
    """The base64 text. Only its type and that it is not blank are checked here; decoding is in app.media."""
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "The content must be a base64 string.")
    if not value.strip():
        raise FieldIssue(DetailCode.REQUIRED, "The content is required.")
    return value


def validate_user_id(value: object) -> str:
    """A user ID: a canonical UUID string. Returned in lower case."""
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "The user ID must be a UUID string.")
    canonical = canonical_uuid(value)
    if canonical is None:
        raise FieldIssue(DetailCode.INVALID, "The user ID must be a UUID.")
    return canonical


def parse_create(payload: dict[str, Any]) -> CreateInput:
    errors = FieldErrorCollector()
    name = _create_name(payload, errors)
    content = _required(payload, "contentBase64", errors, validate_content)
    selected = _optional_user_id(payload, "selectedUserId", errors)
    errors.raise_if_any()
    return CreateInput(name=_must(name), content_base64=_must(content), selected_user_id=selected)


def parse_replace(payload: dict[str, Any]) -> ReplaceInput:
    """Replacement: contentBase64 is required. An absent name keeps the stored name. A present name follows the PATCH
    rules: an empty or blank name is INVALID on name (owner decision, 2026-12-15).
    """
    errors = FieldErrorCollector()
    content = _required(payload, "contentBase64", errors, validate_content)
    name = _optional_update_name(payload, errors)
    errors.raise_if_any()
    return ReplaceInput(content_base64=_must(content), name=name)


def parse_update(payload: dict[str, Any]) -> UpdateInput:
    """At least one of name or selectedUserId must be present (contract: NO_UPDATABLE_FIELD on body)."""
    has_name = "name" in payload
    has_selected = "selectedUserId" in payload
    if not has_name and not has_selected:
        raise ApiError(
            400,
            ErrorCode.VALIDATION_FAILED,
            "The request has no field that can be updated.",
            [FieldError("body", DetailCode.NO_UPDATABLE_FIELD, "Send name or selectedUserId.")],
        )
    errors = FieldErrorCollector()
    name = errors.check("name", validate_update_name, payload["name"]) if has_name else None
    selected: str | None = None
    if has_selected:
        selected = _optional_value(payload["selectedUserId"], "selectedUserId", errors, validate_user_id)
    errors.raise_if_any()
    return UpdateInput(name=name, selection_given=has_selected, selected_user_id=selected)


def _required(
    payload: dict[str, Any],
    key: str,
    errors: FieldErrorCollector,
    validator: Callable[[object], str],
) -> str | None:
    if key not in payload:
        errors.add(key, DetailCode.REQUIRED, f"The field {key} is required.")
        return None
    return errors.check(key, validator, payload[key])


def _create_name(payload: dict[str, Any], errors: FieldErrorCollector) -> str | None:
    """The upload name (BR-22, AC-23, AC-26; contract 1.0.1, design 5.1 step 2 and 5.9).

    name is used when present. If fileName is also sent and invalid, it is refused on fileName even though name is
    valid. Without name, the name is the base name of fileName without its extension. Neither present, or an empty
    result, is REQUIRED on name. The result is trimmed and truncated by validate_name.
    """
    if "name" in payload:
        if "fileName" in payload:
            errors.check("fileName", validate_present_file_name, payload["fileName"])
        return errors.check("name", validate_name, payload["name"])
    if "fileName" not in payload:
        errors.add("name", DetailCode.REQUIRED, "The field name is required.")
        return None
    file_name = errors.check("fileName", validate_file_name, payload["fileName"])
    if file_name is None:
        return None
    return errors.check("name", validate_name, name_from_file_name(file_name))


def _optional_update_name(payload: dict[str, Any], errors: FieldErrorCollector) -> str | None:
    if "name" not in payload:
        return None
    return errors.check("name", validate_update_name, payload["name"])


def _optional_user_id(payload: dict[str, Any], key: str, errors: FieldErrorCollector) -> str | None:
    if key not in payload:
        return None
    return _optional_value(payload[key], key, errors, validate_user_id)


def _optional_value(
    value: object,
    key: str,
    errors: FieldErrorCollector,
    validator: Callable[[object], str],
) -> str | None:
    """None is a valid value for a nullable field (no selected user, or access revoked)."""
    if value is None:
        return None
    return errors.check(key, validator, value)


def _must(value: str | None) -> str:
    """Return a validated value. Called only after the collector reported no errors."""
    if value is None:
        raise RuntimeError("validated value is missing")
    return value
