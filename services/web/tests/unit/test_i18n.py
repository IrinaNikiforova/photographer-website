"""EN and FR text: same keys, matching placeholders, no English left in FR (REQ-004 BR-4)."""

from __future__ import annotations

import re

import pytest

from app.i18n import LANGUAGES, MESSAGES, translate

# Values that are the same in both languages on purpose (brand name, a sample name from the design, units).
SAME_IN_BOTH: frozenset[str] = frozenset(
    {
        "brand",
        "home.name",
        "about_name",
        "packages.price",
        "packages.discount_fixed",
        "packages.discount_percent",
        "packages.minutes",
        "pPortrait",  # the French word for the package name is the same (mockup Main.dc.html)
    }
)
PLACEHOLDER = re.compile(r"\{(\w+)\}")


@pytest.mark.ac("BR-4")
def test_english_and_french_have_the_same_keys() -> None:
    assert set(MESSAGES["en"]) == set(MESSAGES["fr"])
    assert set(LANGUAGES) == {"en", "fr"}


def test_every_text_is_not_empty() -> None:
    for language, texts in MESSAGES.items():
        for key, text in texts.items():
            assert text.strip(), f"{language}:{key} is empty"


def test_placeholders_match_between_languages() -> None:
    for key in MESSAGES["en"]:
        english = set(PLACEHOLDER.findall(MESSAGES["en"][key]))
        french = set(PLACEHOLDER.findall(MESSAGES["fr"][key]))
        assert english == french, key


@pytest.mark.ac("BR-4")
def test_french_text_is_not_a_copy_of_the_english_text() -> None:
    for key, english in MESSAGES["en"].items():
        if key in SAME_IN_BOTH:
            continue
        assert MESSAGES["fr"][key] != english, f"{key} is still English in the French dictionary"


def test_translate_fills_placeholders_in_the_requested_language() -> None:
    assert translate("en", "client.greeting", name="Ann") == "Hello, Ann"
    assert translate("fr", "client.greeting", name="Ann") == "Bonjour, Ann"


def test_unknown_key_raises() -> None:
    with pytest.raises(KeyError):
        translate("en", "no.such.key")
