"""Language from the URL prefix, the stored cookie and the root redirect. Accept-Language is not read (ADR-0014 11)."""

from __future__ import annotations

import pytest

from app.language import language_from_cookie, language_from_path, language_prefix, root_language


@pytest.mark.ac("AC-1", "BR-3")
@pytest.mark.parametrize(
    ("cookie", "expected"),
    [(None, "en"), ("fr", "fr"), ("en", "en"), ("de", "en"), ("", "en")],
)
def test_root_opens_the_stored_language_or_english(cookie: str | None, expected: str) -> None:
    assert root_language(cookie) == expected


def test_unknown_cookie_value_is_not_a_language() -> None:
    assert language_from_cookie("de") is None
    assert language_from_cookie(None) is None


@pytest.mark.ac("BR-2")
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/fr/packages", "fr"),
        ("/fr/", "fr"),
        ("/fr", "fr"),
        ("/en/client", "en"),
        ("/packages", "en"),
        ("/", "en"),
        ("/frx/packages", "en"),
        ("/de/packages", "en"),
        ("/language/fr", "en"),
    ],
)
def test_url_prefix_sets_the_page_language(path: str, expected: str) -> None:
    assert language_from_path(path) == expected


@pytest.mark.ac("BR-2")
@pytest.mark.parametrize(
    ("path", "expected"),
    [("/fr/packages", "fr"), ("/en", "en"), ("/", None), ("/packages", None), ("/de/packages", None), ("/frx/", None)],
)
def test_language_prefix_is_none_for_a_path_without_a_supported_prefix(path: str, expected: str | None) -> None:
    assert language_prefix(path) == expected
