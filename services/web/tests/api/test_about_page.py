"""About page: name heading, bio in EN and FR, links, and the omitted statistics and contact details.

The bio strings are copied from docs/design/photo-site/About.dc.html. Statistics and contact placeholders are left out
because the owner has not supplied the values (OQ-146). The route, language prefix and 404 rules are unchanged.
"""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from tests.support import body_text

pytestmark = pytest.mark.api

NAME = "Iryna Nikiforova"

BIO_EN: tuple[str, ...] = (
    "Hi, I'm Iryna, a family and portrait photographer based in Ottawa, Ontario. I specialize in capturing genuine "
    "emotions, meaningful connections, and the beauty of everyday moments.",
    "I offer family photography sessions in a studio or in the comfort of your own home, as well as individual "
    "portrait sessions. My approach is warm, natural, and personal, creating a relaxed atmosphere where you can feel "
    "comfortable and be yourself in front of the camera.",
    "I believe the most beautiful photographs are those that tell a story, reflect your personality, and capture "
    "authentic emotions rather than perfectly posed moments.",
    "Whether I'm photographing your family or creating an individual portrait, my goal is to create timeless, elegant "
    "images that you will treasure for years to come.",
)

BIO_FR: tuple[str, ...] = (
    "Bonjour, je suis Iryna, photographe de famille et de portrait basée à Ottawa, en Ontario. Je me spécialise dans "
    "la capture d'émotions sincères, de liens authentiques et de la beauté des moments du quotidien.",
    "Je propose des séances photo de famille en studio ou au confort de votre domicile, ainsi que des séances portrait "
    "individuelles. Mon approche est chaleureuse, naturelle et personnelle : une atmosphère détendue dans laquelle "
    "vous vous sentez à l'aise et pouvez être vous-même devant l'objectif.",
    "Je crois que les plus belles photographies sont celles qui racontent une histoire, reflètent votre "
    "personnalité et "
    "capturent des émotions authentiques plutôt que des instants parfaitement posés.",
    "Qu'il s'agisse de photographier votre famille ou de réaliser un portrait individuel, "
    "mon objectif est de créer des "
    "images intemporelles et élégantes que vous chérirez pendant des années.",
)

ENGLISH_STATISTICS: tuple[str, ...] = ("years of experience", "happy clients")
FRENCH_STATISTICS: tuple[str, ...] = ("années d'expérience", "clients satisfaits")
CONTACT_PLACEHOLDERS: tuple[str, ...] = (
    "[PHONE]",
    "[ADDRESS]",
    "studio-lumiere.com",
    "hello@",
    "Email:",
    "Phone",
    "Address",
    "Téléphone",
    "Adresse",
)
PLACEHOLDER_TEXTS: tuple[str, ...] = (
    "This page is not available yet.",
    "Cette page n'est pas encore disponible.",
)


@pytest.mark.ac("AC-3")
def test_about_shows_the_name_heading_and_the_english_bio(client: FlaskClient) -> None:
    response = client.get("/en/about")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="en">' in text
    assert f"<h1>{NAME}</h1>" in text
    for paragraph in BIO_EN:
        assert f"<p>{paragraph}</p>" in text


@pytest.mark.ac("AC-3")
def test_about_shows_the_french_bio_and_no_english_bio(client: FlaskClient) -> None:
    response = client.get("/fr/about")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="fr">' in text
    assert f"<h1>{NAME}</h1>" in text
    for paragraph in BIO_FR:
        assert f"<p>{paragraph}</p>" in text
    assert BIO_EN[0] not in text
    assert "Hi, I'm Iryna" not in text


PORTRAIT_IMAGE = re.compile(r'<img class="about-portrait" src="/static/img/about-portrait\.png" alt="([^"]+)">')
PORTRAIT_ALT: dict[str, str] = {"/en/about": "Photographer portrait", "/fr/about": "Portrait du photographe"}


@pytest.mark.ac("AC-3")
@pytest.mark.parametrize("path", ["/en/about", "/fr/about"])
def test_about_shows_the_portrait_photo_before_the_text(client: FlaskClient, path: str) -> None:
    text = body_text(client.get(path))
    match = PORTRAIT_IMAGE.search(text)
    assert match is not None, "the portrait img element with the static src is missing on About"
    assert match.group(1) == PORTRAIT_ALT[path]
    assert text.index(match.group(0)) < text.index('<div class="about-text">')
    assert 'role="img"' not in text
    assert "about_portrait_alt" not in text


def test_about_portrait_file_is_served_as_png(client: FlaskClient) -> None:
    response = client.get("/static/img/about-portrait.png")
    try:
        assert response.status_code == 200
        assert response.mimetype == "image/png"
        assert response.get_data().startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        response.close()


@pytest.mark.ac("AC-3")
@pytest.mark.parametrize("path", ["/en/about", "/fr/about"])
def test_about_placeholder_text_is_gone_in_both_languages(client: FlaskClient, path: str) -> None:
    text = body_text(client.get(path))
    for placeholder in PLACEHOLDER_TEXTS:
        assert placeholder not in text


@pytest.mark.parametrize(
    ("path", "statistics"),
    [("/en/about", ENGLISH_STATISTICS), ("/fr/about", FRENCH_STATISTICS)],
)
def test_about_has_no_statistics_placeholders(client: FlaskClient, path: str, statistics: tuple[str, ...]) -> None:
    """The [N] statistics are not shown: the owner has not supplied the numbers (OQ-146)."""
    text = body_text(client.get(path))
    assert "[N]" not in text
    for label in statistics:
        assert label not in text


@pytest.mark.parametrize("path", ["/en/about", "/fr/about"])
def test_about_has_no_contact_placeholders(client: FlaskClient, path: str) -> None:
    """The contact details are not shown on About: the owner has not supplied them (OQ-146)."""
    text = body_text(client.get(path))
    for placeholder in CONTACT_PLACEHOLDERS:
        assert placeholder not in text


@pytest.mark.ac("BR-7")
@pytest.mark.parametrize(
    ("path", "packages_label", "client_label"),
    [("/en/about", "Choose a package", "Client area"), ("/fr/about", "Choisir un forfait", "Espace client")],
)
def test_about_links_to_packages_and_the_client_area(
    client: FlaskClient, path: str, packages_label: str, client_label: str
) -> None:
    text = body_text(client.get(path))
    lang = path.split("/")[1]
    assert f'href="/{lang}/packages"' in text
    assert packages_label in text
    assert f'href="/{lang}/client"' in text
    assert client_label in text


@pytest.mark.ac("AC-2")
def test_about_keeps_the_navigation_and_the_language_switch(client: FlaskClient) -> None:
    text = body_text(client.get("/en/about"))
    assert 'href="/en/packages"' in text
    assert '<a href="/en/about" aria-current="page">About</a>' in text
    assert 'href="/language/fr?page=about"' in text
    assert "Works" not in text  # no Works item (AC-4)


@pytest.mark.ac("AC-2")
def test_about_without_a_language_prefix_or_with_an_unknown_one_is_not_found(client: FlaskClient) -> None:
    assert client.get("/about").status_code == 404
    assert client.get("/de/about").status_code == 404


@pytest.mark.ac("AC-25", "BR-24")
def test_about_in_english_with_a_french_cookie_is_english_and_stores_english(client: FlaskClient) -> None:
    client.set_cookie("gn_lang", "fr")
    response = client.get("/en/about")
    text = body_text(response)
    assert response.status_code == 200
    assert '<html lang="en">' in text
    assert BIO_EN[0] in text
    cookies = [item for item in response.headers.getlist("Set-Cookie") if item.startswith("gn_lang=")]
    assert len(cookies) == 1
    assert cookies[0].startswith("gn_lang=en;")
