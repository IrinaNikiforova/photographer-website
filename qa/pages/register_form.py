"""The registration form (REQ-004 AC-11, BR-15). One object for the form on the sign-in and the register page."""

from __future__ import annotations

from playwright.sync_api import Locator

from data.ui_text import SiteText


class RegisterForm:
    def __init__(self, form: Locator, text: SiteText) -> None:
        self._form = form
        self._text = text

    def form(self) -> Locator:
        return self._form

    def first_name(self) -> Locator:
        return self._form.get_by_label(self._text.register_first_name, exact=True)

    def last_name(self) -> Locator:
        return self._form.get_by_label(self._text.register_last_name, exact=True)

    def date_of_birth(self) -> Locator:
        return self._form.get_by_label(self._text.register_date_of_birth, exact=True)

    def email(self) -> Locator:
        return self._form.get_by_label(self._text.register_email, exact=True)

    def password(self) -> Locator:
        return self._form.get_by_label(self._text.register_password, exact=True)

    def password_hint(self) -> Locator:
        return self._form.get_by_text(self._text.register_password_hint, exact=True)

    def input_controls(self) -> Locator:
        """Every visible input of the form. The form has five, and none is a phone number (BR-15)."""
        return self._form.locator("input:not([type='hidden'])")

    def fill(
        self,
        *,
        first_name: str,
        last_name: str,
        date_of_birth: str,
        email: str,
        password: str,
    ) -> None:
        """Fill the five fields. An empty string clears the field."""
        self.first_name().fill(first_name)
        self.last_name().fill(last_name)
        self.date_of_birth().fill(date_of_birth)
        self.email().fill(email)
        self.password().fill(password)

    def submit(self) -> None:
        self._form.get_by_role("button", name=self._text.register_submit, exact=True).click()

    def remove_password_length_limit(self) -> None:
        """Remove the maxlength of the password field, so that fill() can set a value longer than 10 characters.

        Used only to test the server rule for a longer password. A visitor cannot type past the limit (see the
        password-field test in test_register.py).
        """
        self.password().evaluate("(field) => { field.removeAttribute('maxlength'); }")

    def submit_without_browser_checks(self) -> None:
        """Submit with the HTML5 checks switched off, so the server-side rule is what answers.

        The fields are marked required. A browser that enforces them never sends a blank field, and the server check
        for that field would not be exercised. Switching the checks off for this one submit is a test setup step, not a
        change of the site.
        """
        self._form.evaluate("(form) => { form.noValidate = true; }")
        self.submit()
