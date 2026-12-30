"""Elements shared by every page of the web site: header, language switch, sign-in and sign-out, messages.

Selectors use the accessible role and name of each element. The names come from the page language (data/ui_text.py).
"""

from __future__ import annotations

from playwright.sync_api import Locator, Page

from data.ui_text import SiteText
from pages.register_form import RegisterForm


class SitePage:
    def __init__(self, page: Page, text: SiteText) -> None:
        self.page = page
        self.text = text

    def goto(self, path: str) -> None:
        """Open a path of the site (relative to the base URL of the browser context)."""
        self.page.goto(path)

    def header(self) -> Locator:
        """The site header (role banner). Header links are scoped here, because a page can repeat a link text."""
        return self.page.get_by_role("banner")

    def language_switch(self) -> Locator:
        return self.header().get_by_role("link", name=self.text.language_switch, exact=True)

    def nav_sign_in_link(self) -> Locator:
        return self.header().get_by_role("link", name=self.text.nav_sign_in, exact=True)

    def nav_register_link(self) -> Locator:
        return self.header().get_by_role("link", name=self.text.nav_register, exact=True)

    def nav_client_area_link(self) -> Locator:
        return self.header().get_by_role("link", name=self.text.nav_client_area, exact=True)

    def nav_sign_out_button(self) -> Locator:
        return self.header().get_by_role("button", name=self.text.nav_sign_out, exact=True)

    def main_heading(self) -> Locator:
        return self.page.get_by_role("heading", level=1)

    def alert_messages(self) -> Locator:
        """The items of the error list (role alert). Empty when the page shows no error."""
        return self.page.get_by_role("alert").get_by_role("listitem")

    def status_notice(self) -> Locator:
        """The success notice (role status), for example after a registration."""
        return self.page.get_by_role("status")

    def sign_out(self) -> None:
        self.nav_sign_out_button().click()

    def register_form(self) -> RegisterForm:
        """The registration form, found by its submit button. The sign-in and register pages show the same form."""
        form = self.page.locator("form").filter(
            has=self.page.get_by_role("button", name=self.text.register_submit, exact=True)
        )
        return RegisterForm(form, self.text)

    def sign_in_form(self) -> Locator:
        """The sign-in form, found by its submit button."""
        return self.page.locator("form").filter(
            has=self.page.get_by_role("button", name=self.text.sign_in_submit, exact=True)
        )
