"""Static checks of site.css for the phone layout (BUG-002). The file text is read; nothing is rendered.

A browser check at 390 px (no horizontal scroll, grid columns, aspect ratio of the photos) is still needed. It is not
done here. The rules are read from the file, not from a rendered page.
"""

from __future__ import annotations

import re
from pathlib import Path

STYLESHEET = Path(__file__).resolve().parents[2] / "app" / "static" / "css" / "site.css"
MEDIA_PHONE = re.compile(r"@media\s*\(\s*max-width\s*:\s*(\d+)px\s*\)\s*\{")
PHONE_MAX_WIDTH_RANGE = range(480, 641)  # "around 600px"


def _css() -> str:
    return STYLESHEET.read_text(encoding="utf-8")


def _block_after(css: str, start: int) -> str:
    """The text between the '{' at or after start and its matching '}'. The CSS here has no braces in strings."""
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


def _phone_media_body() -> str:
    match = MEDIA_PHONE.search(_css())
    assert match is not None, "site.css has no @media (max-width: ...px) rule"
    assert int(match.group(1)) in PHONE_MAX_WIDTH_RANGE, f"phone breakpoint is {match.group(1)}px, expected about 600px"
    return _block_after(_css(), match.start())


def _rule_body(css: str, selector: str) -> str:
    """The declarations of the last rule whose selector list is exactly selector (later rules override earlier ones)."""
    pattern = re.compile(rf"(?:^|\}}|\n)\s*{re.escape(selector)}\s*\{{")
    matches = list(pattern.finditer(css))
    assert matches, f"no rule for {selector} in the block"
    return _block_after(css, matches[-1].start())


def test_stylesheet_has_a_phone_media_query_at_about_600px() -> None:
    assert MEDIA_PHONE.search(_css()) is not None


def test_photo_grid_becomes_one_or_two_columns_inside_the_phone_query() -> None:
    body = _rule_body(_phone_media_body(), ".photo-grid")
    assert re.search(r"grid-template-columns:\s*repeat\((1|2),\s*minmax\(0,\s*1fr\)\)", body), body


def test_card_grid_becomes_one_column_inside_the_phone_query() -> None:
    body = _rule_body(_phone_media_body(), ".cards")
    assert re.search(r"grid-template-columns:\s*minmax\(0,\s*1fr\)", body), body


def test_desktop_photo_grid_keeps_four_columns_outside_the_query() -> None:
    css = _css()
    outside = css.replace(_phone_media_body(), "")
    assert "grid-template-columns: repeat(4, minmax(0, 1fr));" in _rule_body(outside, ".photo-grid")


def test_phone_query_keeps_the_sixteen_pixel_side_gutter() -> None:
    body = _rule_body(_phone_media_body(), "main")
    assert re.search(r"padding:\s*\d+px\s+16px\s*;", body), body


def test_photo_images_keep_their_natural_aspect_ratio_at_phone_width() -> None:
    """Images keep height: auto (natural ratio) and the phone rule removes the desktop min-height."""
    css = _css()
    outside = css.replace(_phone_media_body(), "")
    assert "height: auto" in _rule_body(outside, ".photo-item img")
    assert "min-height: 0" in _rule_body(_phone_media_body(), ".photo-item img")
