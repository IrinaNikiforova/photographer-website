"""The Sign in and register page (REQ-004 AC-11, AC-16, AC-17). Sign-in and register cards sit side by side."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

from data.ui_text import SiteText
from pages.site_page import SitePage


class SignInPage(SitePage):
    def __init__(self, page: Page, text: SiteText) -> None:
        super().__init__(page, text)

    def open(self) -> None:
        self.goto(f"/{self.text.lang}/sign-in")

    def sign_in(self, email: str, password: str) -> None:
        form = self.sign_in_form()
        form.get_by_label(self.text.sign_in_email, exact=True).fill(email)
        form.get_by_label(self.text.sign_in_password, exact=True).fill(password)
        form.get_by_role("button", name=self.text.sign_in_submit, exact=True).click()

    def forgot_password_text(self) -> Locator:
        return self.page.get_by_text(self.text.forgot_password, exact=True)

    def register_card_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=self.text.register_heading, exact=True)
