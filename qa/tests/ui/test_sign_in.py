"""Sign-in, sign-out and the client area for anonymous visitors (REQ-004 AC-16, AC-17, AC-19, AC-24).

The accounts are created through the user-service API in each test (data/ui_accounts.py). The demo client account of
the product is not used.
"""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from data.ui_accounts import Account, new_email
from data.ui_text import EN
from pages.client_area_page import ClientAreaPage
from pages.sign_in_page import SignInPage

WRONG_PASSWORD = "Wrong9!zz"  # a placeholder that is not the password of any test account


@pytest.mark.ui
@pytest.mark.p0
@pytest.mark.ac("AC-16")
def test_sign_in_with_client_account_lands_on_client_area(page: Page, make_account: Callable[[str], Account]) -> None:
    """A signed-in ACTIVE USER account is taken to the Client area (REQ-004 AC-16, REQ-001 BR-46)."""
    account = make_account("ui.client")
    sign_in = SignInPage(page, EN)
    sign_in.open()

    sign_in.sign_in(account.email, account.password)

    expect(page).to_have_url(re.compile(r"/en/client$"))
    expect(page.get_by_role("heading", name=EN.client_heading, exact=True)).to_be_visible()
    expect(sign_in.nav_sign_out_button()).to_be_visible()


@pytest.mark.ui
@pytest.mark.p0
@pytest.mark.ac("AC-17")
def test_wrong_password_and_unknown_email_show_the_same_single_message(
    page: Page, make_account: Callable[[str], Account]
) -> None:
    """A wrong password and an e-mail with no account give the same one message, and the visitor stays signed out
    (REQ-004 AC-17, BR-22; OQ-035 answered by the owner)."""
    account = make_account("ui.wrongpass")
    sign_in = SignInPage(page, EN)
    sign_in.open()

    sign_in.sign_in(account.email, WRONG_PASSWORD)
    expect(sign_in.alert_messages()).to_have_text([EN.msg_sign_in_failed])

    sign_in.open()
    sign_in.sign_in(new_email("ui.unknown"), WRONG_PASSWORD)
    expect(sign_in.alert_messages()).to_have_text([EN.msg_sign_in_failed])
    expect(sign_in.nav_sign_in_link()).to_be_visible()


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-24")
def test_sign_out_ends_the_browser_session_and_hides_the_client_area(
    page: Page, make_account: Callable[[str], Account]
) -> None:
    """Sign-out is local: the client area is no longer shown until the visitor signs in again (REQ-004 AC-24, BR-8)."""
    account = make_account("ui.signout")
    sign_in = SignInPage(page, EN)
    sign_in.open()
    sign_in.sign_in(account.email, account.password)
    expect(page).to_have_url(re.compile(r"/en/client$"))

    sign_in.sign_out()

    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    expect(sign_in.nav_sign_in_link()).to_be_visible()
    client = ClientAreaPage(page, EN)
    client.open()
    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    expect(sign_in.sign_in_form()).to_be_visible()


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-19")
def test_anonymous_visitor_is_sent_from_client_area_to_sign_in(page: Page) -> None:
    """An anonymous visitor who opens the Client area is sent to the sign-in page and sees no client content
    (REQ-004 AC-19)."""
    client = ClientAreaPage(page, EN)

    client.open()

    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    expect(page.get_by_role("heading", name=EN.client_heading, exact=True)).to_have_count(0)
    expect(page.get_by_role("img")).to_have_count(0)
