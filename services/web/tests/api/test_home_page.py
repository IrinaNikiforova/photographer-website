"""Home page: photographer name, hero photo, and no Works item (REQ-004 AC-3, AC-4, BR-7; owner decision of 2026-12-18).

The hero photo is the mockup image docs/design/photo-site/images/hero.png, copied to app/static/img/hero.png.
"""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from tests.support import body_text

pytestmark = pytest.mark.api

HERO_IMAGE = re.compile(r'<img class="home-hero__photo" src="/static/img/hero\.png" alt="([^"]+)">')
SITE_NAVIGATION = re.compile(r'<nav class="site-nav".*?</nav>', re.DOTALL)
FORMER_PLACEHOLDER_NAME = "Kovaleva"


@pytest.mark.ac("AC-3")
def test_home_shows_the_photographer_name_in_english(client: FlaskClient) -> None:
    text = body_text(client.get("/en/"))
    assert "<h1>Iryna Nikiforova</h1>" in text
    assert FORMER_PLACEHOLDER_NAME not in text


@pytest.mark.ac("AC-3")
def test_home_shows_the_photographer_name_in_french(client: FlaskClient) -> None:
    text = body_text(client.get("/fr/"))
    assert "<h1>Iryna Nikiforova</h1>" in text
    assert FORMER_PLACEHOLDER_NAME not in text


@pytest.mark.parametrize(("path", "alt_text"), [("/en/", "Hero photo"), ("/fr/", "Photo principale")])
def test_home_shows_the_hero_photo_above_the_business_card(client: FlaskClient, path: str, alt_text: str) -> None:
    text = body_text(client.get(path))
    match = HERO_IMAGE.search(text)
    assert match is not None, "the hero image element is missing on Home"
    assert match.group(1) == alt_text
    assert text.index(match.group(0)) < text.index('<div class="home-card">')


def test_hero_image_file_is_served_as_png(client: FlaskClient) -> None:
    response = client.get("/static/img/hero.png")
    try:
        assert response.status_code == 200
        assert response.mimetype == "image/png"
        assert response.get_data().startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        response.close()


@pytest.mark.ac("AC-4")
@pytest.mark.parametrize("path", ["/en/", "/fr/"])
def test_home_navigation_has_no_works_item_and_no_latest_work_tiles(client: FlaskClient, path: str) -> None:
    text = body_text(client.get(path))
    navigation = SITE_NAVIGATION.search(text)
    assert navigation is not None
    assert "Works" not in navigation.group(0)
    assert "Œuvres" not in navigation.group(0)
    assert "Latest work" not in text
    assert "Dernières œuvres" not in text
    assert "View works" not in text
    assert "Voir les œuvres" not in text
