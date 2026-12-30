"""Registration on the Sign in and register page (REQ-004 AC-11 to AC-15, BR-15 to BR-19).

Every test creates its own data: the account it needs comes from the user-service API (data/ui_accounts.py), and each
registration uses a run-unique e-mail. No account is deleted, because the API has no delete (BR-34).
"""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from clients.api import ApiClient
from data.identities import (
    ADULT_DATE_OF_BIRTH,
    DEFAULT_FIRST_NAME,
    DEFAULT_LAST_NAME,
    DEFAULT_PASSWORD,
    SEED_ADMIN_EMAIL,
)
from data.ui_accounts import Account, can_sign_in, first_name_of, new_email, years_ago
from data.ui_text import EN, FR, SiteText
from pages.sign_in_page import SignInPage

LANGUAGES = pytest.mark.parametrize("text", [EN, FR], ids=["en", "fr"])


def _valid_fields(email: str, password: str = DEFAULT_PASSWORD) -> dict[str, str]:
    """The five registration fields with valid values. Tests change one field at a time."""
    return {
        "first_name": DEFAULT_FIRST_NAME,
        "last_name": DEFAULT_LAST_NAME,
        "date_of_birth": ADULT_DATE_OF_BIRTH,
        "email": email,
        "password": password,
    }


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-11")
@pytest.mark.bug("BUG-001")
@LANGUAGES
def test_sign_in_page_shows_register_form_beside_sign_in_form(page: Page, text: SiteText) -> None:
    """The Sign in and register page has the sign-in form and the five-field registration form side by side, with the
    password hint, no phone field, and a static forgot-password text with no link (REQ-004 AC-11, BR-15, BR-16)."""
    page.set_viewport_size({"width": 1280, "height": 900})
    sign_in = SignInPage(page, text)
    sign_in.open()
    register = sign_in.register_form()

    expect(sign_in.register_card_heading()).to_be_visible()
    for field in (register.first_name(), register.last_name(), register.date_of_birth(), register.email()):
        expect(field).to_be_visible()
    expect(register.password()).to_be_visible()
    expect(register.password_hint()).to_be_visible()
    expect(register.input_controls()).to_have_count(5)
    expect(sign_in.forgot_password_text()).to_be_visible()
    expect(sign_in.forgot_password_text().get_by_role("link")).to_have_count(0)

    sign_in_box = sign_in.sign_in_form().bounding_box()
    register_box = register.form().bounding_box()
    assert sign_in_box is not None and register_box is not None
    assert register_box["x"] >= sign_in_box["x"] + sign_in_box["width"], "the register form is not beside sign-in"


@pytest.mark.ui
@pytest.mark.p0
@pytest.mark.ac("AC-13")
def test_valid_registration_shows_success_notice_and_does_not_sign_in(page: Page, ui_api: ApiClient) -> None:
    """A valid registration shows the success notice, creates the account, and does not sign the visitor in
    (REQ-004 AC-13, BR-17)."""
    email = new_email("ui.register")
    sign_in = SignInPage(page, EN)
    sign_in.open()

    sign_in.register_form().fill(**_valid_fields(email))
    sign_in.register_form().submit()

    expect(sign_in.status_notice()).to_have_text(EN.msg_register_success)
    expect(sign_in.nav_sign_out_button()).to_have_count(0)
    expect(sign_in.nav_sign_in_link()).to_be_visible()
    page.goto("/en/client")
    expect(page).to_have_url(re.compile(r"/en/sign-in$"))
    assert can_sign_in(ui_api, email, DEFAULT_PASSWORD), "the account was not created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-14")
def test_duplicate_email_shows_the_same_success_notice_and_changes_nothing(
    page: Page, ui_api: ApiClient, make_account: Callable[[str], Account]
) -> None:
    """An e-mail already in use gets the same success notice as a new one, and the existing account is not changed
    (REQ-004 AC-14, BR-18; REQ-001 BR-52)."""
    account = make_account("ui.existing")
    sign_in = SignInPage(page, EN)
    sign_in.open()

    fields = _valid_fields(account.email)
    fields["first_name"] = "Bea"
    sign_in.register_form().fill(**fields)
    sign_in.register_form().submit()

    expect(sign_in.status_notice()).to_have_text(EN.msg_register_success)
    assert can_sign_in(ui_api, account.email, account.password), "the existing account changed its password"
    assert first_name_of(ui_api, account.email, account.password) == account.first_name, "the existing account changed"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-12")
@LANGUAGES
def test_missing_last_name_shows_page_language_message_and_creates_no_account(
    page: Page, ui_api: ApiClient, text: SiteText
) -> None:
    """A registration with the last name missing creates no account and shows the required-fields message in the
    language of the page (REQ-004 AC-12)."""
    email = new_email("ui.nolastname")
    sign_in = SignInPage(page, text)
    sign_in.open()
    fields = _valid_fields(email)
    fields["last_name"] = ""

    sign_in.register_form().fill(**fields)
    sign_in.register_form().submit_without_browser_checks()

    expect(sign_in.alert_messages()).to_have_text([text.msg_register_required])
    expect(sign_in.status_notice()).to_have_count(0)
    assert not can_sign_in(ui_api, email, DEFAULT_PASSWORD), "an account was created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-12")
@LANGUAGES
def test_under_18_date_of_birth_shows_page_language_message_and_creates_no_account(
    page: Page, ui_api: ApiClient, text: SiteText
) -> None:
    """A registrant under 18 is refused with the age message in the language of the page, and no account is created
    (REQ-004 AC-12, REQ-001 BR-44). The date is ten years back, far from the 18-year boundary (boundary: API suite)."""
    email = new_email("ui.minor")
    sign_in = SignInPage(page, text)
    sign_in.open()
    fields = _valid_fields(email)
    fields["date_of_birth"] = years_ago(10)

    sign_in.register_form().fill(**fields)
    sign_in.register_form().submit()

    expect(sign_in.alert_messages()).to_have_text([text.msg_register_age])
    assert not can_sign_in(ui_api, email, DEFAULT_PASSWORD), "an account was created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-11")
@pytest.mark.ac("AC-12")
@pytest.mark.parametrize(
    "password",
    ["abcdefgh", "Ab1!"],
    ids=["weak-no-digit-no-special", "too-short-4"],
)
@LANGUAGES
def test_password_outside_the_rules_shows_page_language_message(
    page: Page, ui_api: ApiClient, text: SiteText, password: str
) -> None:
    """A password that is weak (no digit, no special character), shorter than 5 or longer than 10 characters is refused
    with the password message in the language of the page, and no account is created (REQ-004 AC-11, AC-12;
    REQ-001 BR-10, BR-11)."""
    email = new_email("ui.password")
    sign_in = SignInPage(page, text)
    sign_in.open()

    sign_in.register_form().fill(**_valid_fields(email, password=password))
    sign_in.register_form().submit()

    expect(sign_in.alert_messages()).to_have_text([text.msg_register_password_policy])
    assert not can_sign_in(ui_api, email, password), "an account was created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-11")
def test_password_field_stops_at_ten_characters(page: Page) -> None:
    """Typing an 11th character into the password field does not add it: the field holds at most 10 characters
    (REQ-004 AC-11, REQ-001 BR-10). The site limits the field; this is what a visitor sees."""
    sign_in = SignInPage(page, EN)
    sign_in.open()
    password = sign_in.register_form().password()

    password.click()
    page.keyboard.type("Abcd1!xyzAB")

    expect(password).to_have_value("Abcd1!xyzA")


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-11")
@pytest.mark.ac("AC-12")
@LANGUAGES
def test_password_longer_than_ten_characters_is_refused_by_the_server(
    page: Page, ui_api: ApiClient, text: SiteText
) -> None:
    """The server refuses an 11-character password with the password message, and creates no account. The browser
    field would not let a visitor type 11 characters (see the test above), so the HTML checks are switched off here to
    exercise the server rule (REQ-004 AC-11, AC-12; REQ-001 BR-10)."""
    email = new_email("ui.toolong")
    too_long = "Abcd1!xyzAB"
    sign_in = SignInPage(page, text)
    sign_in.open()

    sign_in.register_form().remove_password_length_limit()
    sign_in.register_form().fill(**_valid_fields(email, password=too_long))
    expect(sign_in.register_form().password()).to_have_value(too_long)
    sign_in.register_form().submit_without_browser_checks()

    expect(sign_in.alert_messages()).to_have_text([text.msg_register_password_policy])
    assert not can_sign_in(ui_api, email, too_long), "an account was created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-11")
@pytest.mark.parametrize("password", ["Ab1!x", "Abcd1!xyzA"], ids=["min-5", "max-10"])
def test_password_at_the_length_limits_is_accepted(page: Page, ui_api: ApiClient, password: str) -> None:
    """A password of exactly 5 or 10 characters that meets the rules is accepted (REQ-004 AC-11, REQ-001 BR-10)."""
    email = new_email("ui.boundary")
    sign_in = SignInPage(page, EN)
    sign_in.open()

    sign_in.register_form().fill(**_valid_fields(email, password=password))
    sign_in.register_form().submit()

    expect(sign_in.status_notice()).to_have_text(EN.msg_register_success)
    assert can_sign_in(ui_api, email, password), "the account was not created"


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.ac("AC-15")
@LANGUAGES
def test_reserved_seed_email_is_refused_with_generic_error(page: Page, text: SiteText) -> None:
    """The reserved seed e-mail gets the generic refusal in the language of the page, not the success notice
    (REQ-004 AC-15, BR-19; REQ-001 BR-68). The message does not say why."""
    sign_in = SignInPage(page, text)
    sign_in.open()

    sign_in.register_form().fill(**_valid_fields(SEED_ADMIN_EMAIL))
    sign_in.register_form().submit()

    expect(sign_in.alert_messages()).to_have_text([text.msg_register_error])
    expect(sign_in.status_notice()).to_have_count(0)
