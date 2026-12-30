"""Packages dropdown in the top navigation: three package links to the packages page, EN and FR (REQ-004 AC-4).

The dropdown is CSS only (hover and focus-within). The tests read the rendered navigation markup.
"""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from tests.support import body_text

pytestmark = pytest.mark.api

SITE_NAVIGATION = re.compile(r'<nav class="site-nav".*?</nav>', re.DOTALL)
PACKAGES_MENU = re.compile(r'<ul class="nav-menu">(.*?)</ul>', re.DOTALL)
MENU_LINK = re.compile(r'<a href="([^"]+)">([^<]+)</a>')
TRIGGER = re.compile(r'<a class="nav-drop__trigger" href="([^"]+)" aria-haspopup="true"[^>]*>([^<]+)</a>')
SCRIPT = re.compile(r"<script[\s>]", re.IGNORECASE)

# path, language, trigger label, the three dropdown labels
PAGES = [
    ("/en/", "en", "Packages", ["Portrait", "Family at home", "Family in studio"]),
    ("/fr/", "fr", "Forfaits", ["Portrait", "Famille à domicile", "Famille en studio"]),
    ("/en/about", "en", "Packages", ["Portrait", "Family at home", "Family in studio"]),
    ("/fr/about", "fr", "Forfaits", ["Portrait", "Famille à domicile", "Famille en studio"]),
]


def navigation_of(client: FlaskClient, path: str) -> str:
    navigation = SITE_NAVIGATION.search(body_text(client.get(path)))
    assert navigation is not None, f"no site navigation on {path}"
    return navigation.group(0)


@pytest.mark.ac("AC-4")
@pytest.mark.parametrize(("path", "language", "trigger_label", "labels"), PAGES)
def test_packages_dropdown_lists_the_three_packages_in_the_page_language(
    client: FlaskClient, path: str, language: str, trigger_label: str, labels: list[str]
) -> None:
    menu = PACKAGES_MENU.search(navigation_of(client, path))
    assert menu is not None, "the Packages dropdown is missing"
    links = MENU_LINK.findall(menu.group(1))
    assert [label for _, label in links] == labels
    assert [href for href, _ in links] == [f"/{language}/packages"] * 3


@pytest.mark.ac("AC-4")
@pytest.mark.parametrize(("path", "language", "trigger_label", "labels"), PAGES)
def test_packages_trigger_is_a_link_to_the_packages_page(
    client: FlaskClient, path: str, language: str, trigger_label: str, labels: list[str]
) -> None:
    trigger = TRIGGER.search(navigation_of(client, path))
    assert trigger is not None, "the Packages trigger must be a link with aria-haspopup"
    assert trigger.group(1) == f"/{language}/packages"
    assert trigger.group(2) == trigger_label


@pytest.mark.ac("AC-4")
@pytest.mark.parametrize("path", ["/en/", "/fr/", "/en/about", "/fr/about"])
def test_navigation_keeps_the_about_link_has_no_works_item_and_no_script(client: FlaskClient, path: str) -> None:
    navigation = navigation_of(client, path)
    about_label = "About" if path.startswith("/en/") else "À propos"
    assert f">{about_label}</a>" in navigation
    assert "Works" not in navigation
    assert SCRIPT.search(navigation) is None
