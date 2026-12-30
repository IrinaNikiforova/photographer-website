"""The Client area (REQ-004 AC-16, AC-19, AC-24). The page object opens the page; tests assert what is shown."""

from __future__ import annotations

from pages.site_page import SitePage


class ClientAreaPage(SitePage):
    def open(self) -> None:
        self.goto(f"/{self.text.lang}/client")
