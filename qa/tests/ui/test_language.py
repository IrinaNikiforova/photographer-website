"""Language of the site: root redirect, switch, prefix and stored choice (REQ-004 AC-1, AC-2, AC-3, AC-25).

The stored language is checked only through the visible behaviour of the site root, not by reading the cookie name.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from data.ui_text import EN, FR, SiteText
from pages.sign_in_page import SignInPage


@pytest.mark.ui
@pytest.mark.p2
@pytest.mark.ac("AC-1")
def test_site_root_opens_english_for_a_new_visitor(page: Page) -> None:
    """A visitor with no stored language choice who opens the site root sees the English site (REQ-004 AC-1, BR-3)."""
    page.goto("/")

    expect(page).to_have_url(re.compile(r"/en/$"))
    expect(page.locator("html")).to_have_attribute("lang", "en")


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-2")
def test_language_switch_keeps_the_same_page(page: Page) -> None:
    """The switch shows the same page in the other language, and switching back shows it in English (REQ-004 AC-2)."""
    sign_in = SignInPage(page, EN)
    sign_in.open()
    expect(sign_in.main_heading()).to_have_text(EN.sign_in_heading)

    sign_in.language_switch().click()
    expect(page).to_have_url(re.compile(r"/fr/sign-in$"))
    expect(sign_in.main_heading()).to_have_text(FR.sign_in_heading)

    SignInPage(page, FR).language_switch().click()
    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    expect(sign_in.main_heading()).to_have_text(EN.sign_in_heading)


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-3")
@pytest.mark.parametrize("text", [EN, FR], ids=["en", "fr"])
def test_pages_show_only_the_language_of_their_prefix(page: Page, text: SiteText) -> None:
    """The page under /en/ or /fr/ shows its own language: heading, navigation and the forgot-password text, with no
    text of the other language (REQ-004 AC-3)."""
    sign_in = SignInPage(page, text)

    sign_in.open()

    expect(page.locator("html")).to_have_attribute("lang", text.lang)
    expect(sign_in.main_heading()).to_have_text(text.sign_in_heading)
    expect(sign_in.nav_sign_in_link()).to_be_visible()
    expect(sign_in.forgot_password_text()).to_be_visible()
    other = EN if text is FR else FR
    expect(page.get_by_text(other.forgot_password, exact=True)).to_have_count(0)
    expect(page.get_by_text(other.msg_sign_in_failed, exact=True)).to_have_count(0)


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-25")
def test_stored_language_follows_a_prefixed_visit(page: Page) -> None:
    """A page under /en/ shows English and changes the stored choice to English, so the site root opens English
    afterwards (REQ-004 AC-25, BR-24; OQ-147 accepted by the owner)."""
    sign_in = SignInPage(page, EN)
    sign_in.open()
    sign_in.language_switch().click()
    expect(page).to_have_url(re.compile(r"/fr/sign-in$"))

    sign_in.open()

    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    expect(sign_in.main_heading()).to_have_text(EN.sign_in_heading)
    page.goto("/")
    expect(page).to_have_url(re.compile(r"/en/$"))
