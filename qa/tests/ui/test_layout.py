"""Layout smoke: the sign-in page has no horizontal scroll at desktop and phone width (BUG-002).

The check compares the document's scroll width with its client width. A difference means the page scrolls sideways.
This test is the BUG-002 check. It is not marked as a known failure: while BUG-002 is open, a red result is the true
state of the page. See the report that accompanies this file.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from data.ui_text import EN
from pages.sign_in_page import SignInPage


@pytest.mark.ui
@pytest.mark.p1
@pytest.mark.bug("BUG-002")
@pytest.mark.parametrize("width", [1280, 390], ids=["desktop-1280", "phone-390"])
def test_sign_in_page_has_no_horizontal_scroll(page: Page, width: int) -> None:
    """The document is no wider than the viewport at 1280 px (control) and at 390 px (phone), so no sideways scroll
    (BUG-002; the test scope names 390 px for the phone check)."""
    page.set_viewport_size({"width": width, "height": 900})
    sign_in = SignInPage(page, EN)
    sign_in.open()
    expect(sign_in.sign_in_form()).to_be_visible()

    overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")

    assert overflow == 0, f"the page scrolls sideways by {overflow} px at {width} px width"
