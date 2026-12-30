"""Unit tests for request body validation (REQ-002 BR-22, BR-13; AC-23; OpenAPI request schemas)."""

from __future__ import annotations

from typing import Any

import pytest

from app.errors import ApiError, FieldIssue
from app.validation import (
    base_file_name,
    name_from_file_name,
    parse_create,
    parse_replace,
    parse_update,
    strip_extension,
    validate_file_name,
    validate_name,
    validate_user_id,
)
from tests.images import build_jpeg
from tests.support import b64

USER_ID = "7c1d0c4e-2f3a-4b5c-8d9e-0f1a2b3c4d5e"


def _details(error: ApiError) -> list[tuple[str, str]]:
    return [(item.field, str(item.code)) for item in error.details]


@pytest.mark.ac("BR-22")
def test_name_is_trimmed_and_kept_when_between_one_and_128_characters() -> None:
    assert validate_name("  Beach  ") == "Beach"
    assert validate_name("x" * 128) == "x" * 128


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize(("value", "code"), [("", "REQUIRED"), ("   ", "REQUIRED"), (None, "INVALID"), (12, "INVALID")])
def test_blank_or_non_string_name_is_refused(value: object, code: str) -> None:
    with pytest.raises(FieldIssue) as caught:
        validate_name(value)
    assert str(caught.value.code) == code


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    "value",
    ["a\nb", "a\tb", "a\rb", "a\x00b", "a\x1fb", "a\x7fb"],
    ids=["newline", "tab", "carriage-return", "nul", "unit-separator", "del"],
)
def test_name_with_a_control_character_is_refused_as_invalid(value: str) -> None:
    with pytest.raises(FieldIssue) as caught:
        validate_name(value)
    assert str(caught.value.code) == "INVALID"


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize("value", ["Été", "Café 日本", "beach \U0001f3d6"], ids=["latin", "cjk", "emoji"])
def test_name_with_non_ascii_text_is_kept(value: str) -> None:
    assert validate_name(value) == value


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    "value",
    ["a\nb.png", "x\x00.png", "a\tb.png", "a\x7fb.png"],
    ids=["newline", "nul", "tab", "del"],
)
def test_file_name_with_a_control_character_is_refused_as_invalid(value: str) -> None:
    with pytest.raises(FieldIssue) as caught:
        validate_file_name(value)
    assert str(caught.value.code) == "INVALID"


@pytest.mark.ac("BR-22")
def test_file_name_with_non_ascii_text_is_kept() -> None:
    assert validate_file_name("Été café 日本.png") == "Été café 日本.png"


@pytest.mark.ac("BR-22", "AC-26")
def test_name_longer_than_128_characters_is_truncated_to_128() -> None:
    assert validate_name("x" * 129) == "x" * 128
    assert validate_name("y" * 200) == "y" * 128


@pytest.mark.ac("BR-22", "AC-26")
def test_name_is_trimmed_before_it_is_truncated() -> None:
    assert validate_name("  " + "z" * 200 + "  ") == "z" * 128


@pytest.mark.ac("BR-22", "AC-23")
def test_create_without_name_reports_required_on_name_and_nothing_else_is_needed() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("name", "REQUIRED")]


@pytest.mark.ac("AC-23")
def test_create_reports_every_invalid_field_in_one_response() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": 5, "contentBase64": "", "selectedUserId": "not-a-uuid"})
    assert _details(caught.value) == [("name", "INVALID"), ("contentBase64", "REQUIRED"), ("selectedUserId", "INVALID")]


@pytest.mark.ac("BR-13")
def test_create_accepts_null_or_absent_selected_user_and_normalises_its_case() -> None:
    absent = parse_create({"name": "a", "contentBase64": "QUJD"})
    assert absent.selected_user_id is None
    null = parse_create({"name": "a", "contentBase64": "QUJD", "selectedUserId": None})
    assert null.selected_user_id is None
    upper = parse_create({"name": "a", "contentBase64": "QUJD", "selectedUserId": USER_ID.upper()})
    assert upper.selected_user_id == USER_ID


@pytest.mark.ac("BR-13")
@pytest.mark.parametrize("value", ["", "7c1d0c4e2f3a4b5c8d9e0f1a2b3c4d5e", "{7c1d0c4e-2f3a-4b5c-8d9e-0f1a2b3c4d5e}", 3])
def test_user_id_must_be_a_hyphenated_uuid(value: Any) -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": "a", "contentBase64": "QUJD", "selectedUserId": value})
    assert _details(caught.value) == [("selectedUserId", "INVALID")]


def test_validate_user_id_returns_the_lower_case_form() -> None:
    assert validate_user_id(USER_ID.upper()) == USER_ID


@pytest.mark.ac("AC-23")
def test_replace_requires_content_and_keeps_name_when_absent() -> None:
    with pytest.raises(ApiError) as caught:
        parse_replace({"name": "new"})
    assert _details(caught.value) == [("contentBase64", "REQUIRED")]
    kept = parse_replace({"contentBase64": "QUJD"})
    assert kept.name is None
    renamed = parse_replace({"contentBase64": "QUJD", "name": " New "})
    assert renamed.name == "New"


@pytest.mark.ac("AC-14", "AC-21")
def test_update_with_no_known_field_is_no_updatable_field_on_body() -> None:
    with pytest.raises(ApiError) as caught:
        parse_update({"unknown": 1})
    assert caught.value.status == 400
    assert _details(caught.value) == [("body", "NO_UPDATABLE_FIELD")]


@pytest.mark.ac("AC-21", "AC-27")
def test_update_with_null_selected_user_is_a_revocation_request() -> None:
    update = parse_update({"selectedUserId": None})
    assert update.selection_given is True
    assert update.selected_user_id is None
    assert update.name is None


@pytest.mark.ac("AC-14")
def test_update_with_name_only_does_not_touch_the_selection() -> None:
    update = parse_update({"name": "Sunset", "other": "ignored"})
    assert update.name == "Sunset"
    assert update.selection_given is False


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    ("file_name", "expected"),
    [("Beach.jpg", "Beach"), ("a.b.png", "a.b"), ("noextension", "noextension"), ("photo.", "photo"), (".jpg", "")],
)
def test_strip_extension_removes_only_the_part_from_the_last_dot(file_name: str, expected: str) -> None:
    assert strip_extension(file_name) == expected


@pytest.mark.ac("BR-22", "AC-26")
def test_create_takes_the_name_from_file_name_without_extension_and_trims_it() -> None:
    created = parse_create({"fileName": "  Beach .jpg", "contentBase64": b64(build_jpeg())})
    assert created.name == "Beach"


@pytest.mark.ac("BR-22")
def test_create_uses_name_and_ignores_file_name_when_both_are_sent() -> None:
    created = parse_create({"name": "Chosen", "fileName": "Other.jpg", "contentBase64": b64(build_jpeg())})
    assert created.name == "Chosen"


@pytest.mark.ac("BR-22", "AC-23")
def test_create_with_empty_name_does_not_fall_back_to_file_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": "  ", "fileName": "Other.jpg", "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("name", "REQUIRED")]


@pytest.mark.ac("BR-22", "AC-23")
def test_create_with_file_name_empty_after_extension_is_required_on_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"fileName": ".jpg", "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("name", "REQUIRED")]


@pytest.mark.ac("BR-22")
def test_create_with_non_string_file_name_is_invalid_on_file_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"fileName": 5, "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("fileName", "INVALID")]


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    ("file_name", "expected"),
    [
        ("dir.v2/photo.jpg", "photo.jpg"),
        ("holiday/beach", "beach"),
        ("C:\\photos.v2\\beach.png", "beach.png"),
        ("mixed\\dir/beach.png", "beach.png"),
        ("beach.png", "beach.png"),
        ("photos/", ""),
    ],
)
def test_base_file_name_keeps_only_the_last_path_segment(file_name: str, expected: str) -> None:
    assert base_file_name(file_name) == expected


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    ("file_name", "expected"),
    [
        ("dir.v2/photo.jpg", "photo"),
        ("dir.v2/photo", "photo"),
        ("holiday/beach", "beach"),
        ("C:\\photos.v2\\beach.png", "beach"),
        ("dir.v2/.jpg", ""),
        ("dir.v2/archive.tar.gz", "archive.tar"),
        ("photos/", ""),
        ("///", ""),
        ("a/b\\", ""),
    ],
)
def test_name_from_file_name_drops_the_directory_before_the_extension(file_name: str, expected: str) -> None:
    assert name_from_file_name(file_name) == expected


@pytest.mark.ac("BR-22", "AC-26")
@pytest.mark.parametrize(
    ("file_name", "expected"),
    [
        ("dir.v2/photo.jpg", "photo"),
        ("dir.v2/photo", "photo"),
        ("C:\\photos.v2\\beach.png", "beach"),
        ("holiday/beach", "beach"),
    ],
)
def test_create_takes_the_name_from_the_base_name_of_a_path(file_name: str, expected: str) -> None:
    created = parse_create({"fileName": file_name, "contentBase64": b64(build_jpeg())})
    assert created.name == expected


@pytest.mark.ac("BR-22", "AC-23")
def test_create_with_path_whose_base_name_is_only_an_extension_is_required_on_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"fileName": "dir.v2/.jpg", "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("name", "REQUIRED")]


@pytest.mark.ac("BR-22")
def test_create_uses_name_and_not_the_path_of_file_name_when_both_are_sent() -> None:
    created = parse_create(
        {"name": "Chosen", "fileName": "C:\\photos.v2\\beach.png", "contentBase64": b64(build_jpeg())}
    )
    assert created.name == "Chosen"


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize(
    ("file_name", "code"),
    [("", "INVALID"), ("   ", "INVALID"), (5, "INVALID"), (None, "INVALID")],
)
def test_invalid_file_name_is_refused_on_file_name_even_when_name_is_valid(file_name: Any, code: str) -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": "Chosen", "fileName": file_name, "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("fileName", code)]


@pytest.mark.ac("BR-22", "AC-23")
def test_invalid_file_name_and_invalid_name_are_both_reported_in_one_response() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": "  ", "fileName": 5, "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("fileName", "INVALID"), ("name", "REQUIRED")]


@pytest.mark.ac("BR-22")
def test_valid_file_name_with_dot_only_base_is_not_refused_when_name_is_present() -> None:
    created = parse_create({"name": "Chosen", "fileName": ".jpg", "contentBase64": b64(build_jpeg())})
    assert created.name == "Chosen"


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize("value", ["\ud800", "\udfff", "a\ud800b", "Beach \udc80"])
def test_name_with_a_lone_surrogate_is_refused_as_invalid(value: str) -> None:
    with pytest.raises(FieldIssue) as caught:
        validate_name(value)
    assert str(caught.value.code) == "INVALID"


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize("value", ["\ud800.png", "dir/\udfff.png", "a\ud800b.jpg"])
def test_file_name_with_a_lone_surrogate_is_refused_as_invalid(value: str) -> None:
    with pytest.raises(FieldIssue) as caught:
        validate_file_name(value)
    assert str(caught.value.code) == "INVALID"


@pytest.mark.ac("BR-22", "AC-23")
def test_create_refuses_a_lone_surrogate_file_name_on_file_name_when_no_name_is_sent() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"fileName": "\ud800.png", "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("fileName", "INVALID")]


@pytest.mark.ac("BR-22", "AC-23")
def test_create_refuses_a_lone_surrogate_file_name_even_when_name_is_valid() -> None:
    with pytest.raises(ApiError) as caught:
        parse_create({"name": "Chosen", "fileName": "\ud800.png", "contentBase64": b64(build_jpeg())})
    assert _details(caught.value) == [("fileName", "INVALID")]


@pytest.mark.ac("BR-22")
def test_update_refuses_a_lone_surrogate_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_update({"name": "\ud800"})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("value", ["", "   "])
def test_update_refuses_an_empty_name_as_invalid(value: str) -> None:
    with pytest.raises(ApiError) as caught:
        parse_update({"name": value})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("AC-23", "BR-22")
def test_update_refuses_a_null_name_as_invalid() -> None:
    with pytest.raises(ApiError) as caught:
        parse_update({"name": None})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("AC-23", "BR-22")
@pytest.mark.parametrize("value", ["", "   "])
def test_replace_refuses_an_empty_name_as_invalid(value: str) -> None:
    """Replacement follows the PATCH owner decision (2026-12-15): an empty or blank name is INVALID on name."""
    with pytest.raises(ApiError) as caught:
        parse_replace({"contentBase64": "QUJD", "name": value})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("BR-22")
def test_replace_refuses_a_lone_surrogate_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_replace({"contentBase64": "QUJD", "name": "\ud800"})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize("value", ["\u00c9t\u00e9", "Caf\u00e9 \u65e5\u672c", "\U0001f305 Sunset"])
def test_non_ascii_name_and_file_name_are_kept(value: str) -> None:
    assert validate_name(value) == value
    assert validate_file_name(value + ".png") == value + ".png"
    created = parse_create({"fileName": value + ".png", "contentBase64": b64(build_jpeg())})
    assert created.name == value


@pytest.mark.ac("AC-26", "BR-22")
def test_update_name_of_129_characters_is_truncated_to_128() -> None:
    update = parse_update({"name": "a" * 129})
    assert update.name == "a" * 128


@pytest.mark.ac("AC-26", "BR-22")
def test_replace_name_of_129_characters_is_truncated_to_128() -> None:
    replace = parse_replace({"contentBase64": "QUJD", "name": "b" * 129})
    assert replace.name == "b" * 128


@pytest.mark.ac("AC-23", "BR-22")
def test_replace_with_a_null_name_is_invalid_on_name() -> None:
    with pytest.raises(ApiError) as caught:
        parse_replace({"contentBase64": "QUJD", "name": None})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("AC-26", "BR-22")
def test_update_trims_surrounding_spaces_from_name() -> None:
    update = parse_update({"name": " New "})
    assert update.name == "New"


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    "value", ["\u0007", "New\u0007", "\tNew", "New\t"], ids=["bell", "bell-after", "tab", "tab-after"]
)
def test_update_refuses_a_control_character_in_name_as_invalid(value: str) -> None:
    with pytest.raises(ApiError) as caught:
        parse_update({"name": value})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    "value", ["\u0007", "New\u0007", "\tNew", "New\t"], ids=["bell", "bell-after", "tab", "tab-after"]
)
def test_replace_refuses_a_control_character_in_name_as_invalid(value: str) -> None:
    with pytest.raises(ApiError) as caught:
        parse_replace({"contentBase64": "QUJD", "name": value})
    assert _details(caught.value) == [("name", "INVALID")]


@pytest.mark.ac("BR-22")
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (" New ", "New"),
        ("  New  ", "New"),
        ("\u00a0New", "\u00a0New"),
        ("New\u00a0", "New\u00a0"),
        ("\u3000New\u3000", "\u3000New\u3000"),
        ("\u00a0", "\u00a0"),
    ],
    ids=["ascii-spaces", "two-spaces", "leading-no-break", "trailing-no-break", "ideographic", "only-no-break"],
)
def test_name_trims_only_ordinary_spaces_and_keeps_other_unicode_whitespace(value: str, expected: str) -> None:
    """Owner decision BR-22 (m), 2026-12-15: only U+0020 is trimmed. A no-break or ideographic space is not blank."""
    assert validate_name(value) == expected


@pytest.mark.ac("BR-22", "AC-23")
@pytest.mark.parametrize("value", ["\tNew", "New\t", "\t", " \t "], ids=["leading", "trailing", "only", "mixed"])
def test_tab_in_a_name_is_refused_as_invalid_even_at_the_edges(value: str) -> None:
    """A tab is refused because it is a control character. The trim removes only U+0020 spaces, not tabs."""
    with pytest.raises(FieldIssue) as caught:
        validate_name(value)
    assert str(caught.value.code) == "INVALID"


@pytest.mark.ac("BR-22", "AC-26")
def test_name_whose_128th_character_is_a_space_keeps_that_space() -> None:
    """Owner decision BR-22 (m), 2026-12-15: no second trim after truncation to 128 characters."""
    value = validate_name("a" * 127 + " " + "bcd")

    assert value == "a" * 127 + " "
    assert len(value) == 128
    assert value.endswith(" ")


@pytest.mark.ac("BR-22")
def test_file_name_of_only_a_no_break_space_is_not_empty_when_name_is_sent() -> None:
    """fileName uses the same trim rule as name: a no-break space is not blank (BR-22 (m))."""
    created = parse_create({"name": "Beach", "fileName": "\u00a0", "contentBase64": b64(build_jpeg())})
    assert created.name == "Beach"
