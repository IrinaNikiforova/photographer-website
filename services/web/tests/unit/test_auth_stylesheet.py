"""Static checks of site.css for the Sign in and register layout (mockup Auth.dc.html).

The file text is read; nothing is rendered. The browser check at 1280 px and 390 px is done separately.
"""

from __future__ import annotations

import re
from pathlib import Path

STYLESHEET = Path(__file__).resolve().parents[2] / "app" / "static" / "css" / "site.css"
TEMPLATE = Path(__file__).resolve().parents[2] / "app" / "templates" / "_register_form.html"
PHONE_MEDIA = re.compile(r"@media\s*\(\s*max-width\s*:\s*600px\s*\)\s*\{")


def _css() -> str:
    return STYLESHEET.read_text(encoding="utf-8")


def _block_after(css: str, start: int) -> str:
    """The text between the '{' at or after start and its matching '}'."""
    open_index = css.index("{", start)
    depth = 0
    for index in range(open_index, len(css)):
        if css[index] == "{":
            depth += 1
        elif css[index] == "}":
            depth -= 1
            if depth == 0:
                return css[open_index + 1 : index]
    raise AssertionError("unbalanced braces in site.css")


def _rule_body(css: str, selector: str) -> str:
    """The declarations of the last rule whose selector is exactly selector (later rules win)."""
    pattern = re.compile(rf"(?:^|\}}|\n)\s*{re.escape(selector)}\s*\{{")
    matches = list(pattern.finditer(css))
    assert matches, f"no rule for {selector}"
    return _block_after(css, matches[-1].start())


def _desktop_css() -> str:
    """The stylesheet without the phone query body, so the desktop rules are read, not the 600 px overrides."""
    return _css().replace(_phone_body(), "")


def _phone_body() -> str:
    match = PHONE_MEDIA.search(_css())
    assert match is not None, "site.css has no @media (max-width: 600px) rule"
    return _block_after(_css(), match.start())


def test_auth_cards_are_520_px_wide_and_sit_side_by_side_on_desktop() -> None:
    grid = _rule_body(_desktop_css(), ".auth-grid")
    assert "display: flex" in grid
    assert "flex-direction" not in grid  # a row, not a column
    assert "justify-content: center" in grid
    assert "width: 520px" in _rule_body(_desktop_css(), ".auth-card")


def test_auth_inputs_are_full_width_with_mockup_padding_and_border() -> None:
    body = _rule_body(_css(), ".auth-card input")
    assert "width: 100%" in body
    assert "box-sizing: border-box" in body
    assert "padding: 12px 14px" in body  # 12px vertical, 14px horizontal: about 46 px high with a 15px font
    assert "font-size: 15px" in body
    assert "line-height: 1.35" in body  # the body line-height 1.5 would make the box about 48.5 px
    assert "border: 1px solid #c9be9f" in body
    assert "border-radius: 8px" in body


def test_auth_fields_stack_the_label_above_the_input() -> None:
    body = _rule_body(_css(), ".field")
    assert "display: flex" in body
    assert "flex-direction: column" in body
    assert "gap: 8px" in body


def test_auth_card_spacing_matches_the_mockup() -> None:
    card = _rule_body(_desktop_css(), ".auth-card")
    assert "padding: 40px" in card
    assert "border-radius: 12px" in card
    assert "border: 1px solid #dedccd" in card
    assert "gap: 20px" in card


def test_register_button_uses_the_primary_olive_style_like_sign_in() -> None:
    css = _css()
    assert "width: 100%" in _rule_body(css, ".auth-card .button-primary")
    assert "padding: 16px" in _rule_body(css, ".auth-card .button-primary")
    primary = _rule_body(css, ".button-primary")
    assert "background: #5e6b3a" in primary
    assert "color: #ffffff" in primary
    assert ".auth-card .button-dark" not in css


def test_register_submit_is_primary_and_not_dark() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")
    submit = re.search(r'<button type="submit" class="([^"]*)">\{\{ t\(\'register\.submit\'\) \}\}</button>', template)
    assert submit is not None, "register submit button not found in _register_form.html"
    classes = submit.group(1).split()
    assert "button-primary" in classes
    assert "button-dark" not in classes


def test_phone_query_stacks_the_register_fields_in_one_column() -> None:
    phone = _phone_body()
    assert "flex-direction: column" in _rule_body(phone, ".field-row")
    assert "flex: none" in _rule_body(phone, ".field-row > .field")
