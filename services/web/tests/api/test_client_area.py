"""Client area: sign-in gate, greeting, photo grid, "Load more", the USER-only rule and BLOCKED accounts."""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from tests.support import (
    FakeTransport,
    body_text,
    error_reply,
    json_reply,
    photo_view,
    replying,
    sign_in,
    user_view,
)

pytestmark = pytest.mark.api
FIRST_PHOTO = "11111111-1111-4111-8111-111111111111"
SECOND_PHOTO = "22222222-2222-4222-8222-222222222222"
THIRD_PHOTO = "33333333-3333-4333-8333-333333333333"


def photos(items: list[dict[str, object]], next_cursor: str | None = None) -> object:
    return replying(json_reply(200, {"items": items, "nextCursor": next_cursor}))


@pytest.mark.ac("AC-19")
def test_anonymous_visitor_is_sent_to_sign_in_and_no_photo_is_requested(
    client: FlaskClient, fake: FakeTransport
) -> None:
    response = client.get("/en/client")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/sign-in")
    assert fake.sent == []


@pytest.mark.ac("AC-20", "BR-10")
def test_client_area_lists_the_first_page_with_load_more(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on(
        "GET",
        "/api/v1/photos",
        photos([photo_view(FIRST_PHOTO, "Beach", liked=True), photo_view(SECOND_PHOTO, "Garden")], "cursor-2"),
    )
    response = client.get("/en/client")
    text = body_text(response)
    assert response.status_code == 200
    assert "Hello, Ann" in text
    assert "Beach" in text and "Garden" in text
    assert f'src="/en/client/photos/{FIRST_PHOTO}/image"' in text
    assert 'loading="lazy"' in text
    assert 'alt="Beach"' in text
    assert "Liked" in text
    assert "Like" in text
    assert 'data-load-more="photo-list"' in text
    assert "cursor=cursor-2" in text
    assert "/static/js/load-more.js" in text
    sent = fake.calls("GET", "/api/v1/photos")[-1]
    assert sent.token == "t" * 43
    assert sent.query == {}


@pytest.mark.ac("BR-11")
def test_client_area_shows_no_like_counts(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    item = photo_view(FIRST_PHOTO, "Beach")
    # A distinctive count with word boundaries: random tokens on the page (hex, base64) cannot produce it.
    item["likeCount"] = 1234567
    fake.on("GET", "/api/v1/photos", photos([item]))
    text = body_text(client.get("/en/client"))
    assert re.search(r"\b1234567\b", text) is None
    assert "likeCount" not in text


@pytest.mark.ac("AC-20")
def test_load_more_requests_the_next_cursor_and_hides_the_link_at_the_end(
    client: FlaskClient, fake: FakeTransport
) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", photos([photo_view(THIRD_PHOTO, "Third")], None))
    response = client.get("/en/client?cursor=cursor-2")
    assert fake.calls("GET", "/api/v1/photos")[-1].query == {"cursor": "cursor-2"}
    text = body_text(response)
    assert "Third" in text
    assert "data-load-more" not in text


@pytest.mark.ac("BR-20", "AC-18")
def test_client_area_is_refused_to_an_admin_and_no_photo_is_requested(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake, role="ADMIN")
    fake.on("GET", "/api/v1/photos", photos([]))
    text = body_text(client.get("/en/client"))
    assert "Admin tools are not part of this release." in text
    assert fake.calls("GET", "/api/v1/photos") == []


@pytest.mark.ac("AC-10", "BR-13")
def test_blocked_account_loses_the_session_on_its_next_request(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/users/me", replying(error_reply(401, "AUTHENTICATION_FAILED")))
    first = client.get("/en/client")
    assert first.status_code == 302
    assert first.headers["Location"].endswith("/en/sign-in")
    calls = len(fake.sent)
    second = client.get("/en/client")
    assert second.headers["Location"].endswith("/en/sign-in")
    assert len(fake.sent) == calls


@pytest.mark.ac("BR-13")
def test_an_account_that_is_not_active_in_the_answer_ends_the_session(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/users/me", replying(json_reply(200, user_view(status="BLOCKED"))))
    response = client.get("/en/client")
    assert response.headers["Location"].endswith("/en/sign-in")


def test_a_rejected_photo_list_ends_the_session(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", replying(error_reply(401, "AUTHENTICATION_FAILED")))
    response = client.get("/en/client")
    assert response.headers["Location"].endswith("/en/sign-in")
    assert client.get("/en/client").headers["Location"].endswith("/en/sign-in")


def test_photo_service_outage_shows_the_unavailable_page(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", replying(error_reply(503, "SERVICE_UNAVAILABLE")))
    response = client.get("/en/client")
    assert response.status_code == 503
    assert "The service is temporarily unavailable." in body_text(response)


@pytest.mark.ac("AC-3", "AC-20")
def test_french_client_area_is_in_french(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake, lang="fr")
    fake.on("GET", "/api/v1/photos", photos([photo_view(FIRST_PHOTO, "Plage")], "cursor-2"))
    text = body_text(client.get("/fr/client"))
    assert "Bonjour, Ann" in text
    assert "J'aime" in text
    assert "Voir plus" in text
    assert "Hello" not in text
    assert "Load more" not in text


def test_an_empty_grid_says_so(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", photos([]))
    text = body_text(client.get("/en/client"))
    assert "No photos are available yet." in text


@pytest.mark.ac("AC-20")
def test_another_bad_request_with_a_cursor_is_not_taken_for_a_refused_cursor(
    client: FlaskClient, fake: FakeTransport
) -> None:
    sign_in(client, fake)
    fake.on(
        "GET", "/api/v1/photos", replying(error_reply(400, "VALIDATION_FAILED", [{"field": "name", "code": "INVALID"}]))
    )
    response = client.get("/en/client?cursor=some-cursor")
    assert response.status_code == 503
    assert "service is temporarily unavailable" in body_text(response)


@pytest.mark.ac("AC-20")
def test_a_cursor_the_photo_service_refuses_opens_the_first_page(client: FlaskClient, fake: FakeTransport) -> None:
    sign_in(client, fake)
    fake.on(
        "GET",
        "/api/v1/photos",
        replying(error_reply(400, "VALIDATION_FAILED", [{"field": "cursor", "code": "INVALID"}])),
        photos([photo_view(FIRST_PHOTO, "Beach")]),
    )
    response = client.get("/en/client?cursor=not-a-cursor")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/en/client")
    first_page = client.get(response.headers["Location"])
    assert first_page.status_code == 200
    assert "Beach" in body_text(first_page)
    assert "service is temporarily unavailable" not in body_text(first_page)


def _header_and_main(text: str) -> tuple[str, str]:
    header = text.split("<header", 1)[1].split("</header>", 1)[0]
    main = text.split("<main>", 1)[1].split("</main>", 1)[0]
    return header, main


def test_client_greeting_is_in_the_header_and_not_in_the_main_area(client: FlaskClient, fake: FakeTransport) -> None:
    """BUG-003: the greeting sits in the header between the navigation and the header actions (Cabinet.dc.html)."""
    sign_in(client, fake)
    fake.on("GET", "/api/v1/photos", photos([photo_view(FIRST_PHOTO, "Beach")]))
    header, main = _header_and_main(body_text(client.get("/en/client")))
    assert '<p class="greeting header-greeting">Hello, Ann</p>' in header
    assert "Hello, Ann" not in main
    assert header.index("Hello, Ann") < header.index('class="header-actions"')
    assert header.index('class="site-nav"') < header.index("Hello, Ann")


def test_french_client_greeting_is_in_the_header(client: FlaskClient, fake: FakeTransport) -> None:
    """BUG-003: the same header position in French."""
    sign_in(client, fake, lang="fr")
    fake.on("GET", "/api/v1/photos", photos([photo_view(FIRST_PHOTO, "Plage")]))
    header, main = _header_and_main(body_text(client.get("/fr/client")))
    assert '<p class="greeting header-greeting">Bonjour, Ann</p>' in header
    assert "Bonjour, Ann" not in main
