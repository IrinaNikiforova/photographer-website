"""Registration: five fields, no phone, the same success text for a new and a used e-mail, and generic errors."""

from __future__ import annotations

import pytest
from flask.testing import FlaskClient

from tests.support import TEST_ORIGIN, FakeTransport, body_text, error_reply, form_token, json_reply, replying

pytestmark = pytest.mark.api
FORM = {
    "firstName": " Ann ",
    "lastName": "Example",
    "dateOfBirth": "1990-05-17",
    "email": " ann@example.com ",
    "password": "Abc1!",
}
CREATED = json_reply(201, {"id": "2c7e0a8e-7f4b-4c5e-9d2a-1b2c3d4e5f60", "email": "ann@example.com"})


def submit(client: FlaskClient, lang: str = "en", **overrides: str) -> object:
    token = form_token(client, f"/{lang}/register")
    data = {"csrf_token": token, **FORM, **overrides}
    return client.post(f"/{lang}/register", data=data, headers={"Origin": TEST_ORIGIN})


@pytest.mark.ac("AC-11", "BR-15")
def test_registration_form_has_the_five_labelled_fields_and_no_phone_field(client: FlaskClient) -> None:
    text = body_text(client.get("/en/register"))
    assert '<label for="register-first-name">First name</label>' in text
    assert '<label for="register-last-name">Last name</label>' in text
    assert '<label for="register-date-of-birth">Date of birth</label>' in text
    assert '<label for="register-email">Email</label>' in text
    assert '<label for="register-password">Password</label>' in text
    assert "Password: 5 to 10 characters, with letters, a digit and a special character." in text
    assert "phoneNumber" not in text
    assert "Phone" not in text


@pytest.mark.ac("AC-13", "BR-17")
def test_successful_registration_sends_the_trimmed_fields_and_does_not_sign_in(
    client: FlaskClient, fake: FakeTransport
) -> None:
    fake.on("POST", "/api/v1/users", replying(CREATED))
    response = submit(client)
    text = body_text(response)
    assert response.status_code == 200
    assert "Your account has been created. Sign in to continue." in text
    assert fake.calls("POST", "/api/v1/users")[0].body == {
        "firstName": "Ann",
        "lastName": "Example",
        "dateOfBirth": "1990-05-17",
        "email": "ann@example.com",
        "password": "Abc1!",
    }
    assert fake.calls("POST", "/api/v1/users")[0].headers.get("Authorization") is None
    assert "/en/client" not in text


@pytest.mark.ac("AC-14", "BR-18")
def test_an_e_mail_already_in_use_gets_the_same_success_message(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("POST", "/api/v1/users", replying(CREATED))
    text = body_text(submit(client))
    assert "Your account has been created. Sign in to continue." in text
    assert "already" not in text.lower()


@pytest.mark.ac("AC-15", "BR-19")
def test_the_seed_e_mail_gets_a_generic_error_and_no_success_text(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("POST", "/api/v1/users", replying(error_reply(409, "EMAIL_ALREADY_REGISTERED")))
    text = body_text(submit(client, email="admin@gmail.com"))
    assert "The account could not be created. Check the form and try again." in text
    assert "Your account has been created" not in text
    assert "seed" not in text.lower()


@pytest.mark.ac("AC-12")
def test_an_under_age_registration_shows_the_age_message(client: FlaskClient, fake: FakeTransport) -> None:
    detail = [{"field": "dateOfBirth", "code": "MINIMUM_AGE_NOT_MET", "message": "Must be 18."}]
    fake.on("POST", "/api/v1/users", replying(error_reply(400, "VALIDATION_FAILED", detail)))
    text = body_text(submit(client, dateOfBirth="2015-01-01"))
    assert "You must be at least 18 years old to register." in text
    assert "Your account has been created" not in text


@pytest.mark.ac("AC-12")
def test_a_missing_field_is_refused_without_calling_the_api(client: FlaskClient, fake: FakeTransport) -> None:
    text = body_text(submit(client, firstName=""))
    assert "Fill in every field." in text
    assert fake.sent == []


def test_a_date_that_is_not_a_calendar_date_is_refused_without_a_call(client: FlaskClient, fake: FakeTransport) -> None:
    text = body_text(submit(client, dateOfBirth="1990-02-30"))
    assert "Enter a valid date of birth." in text
    assert fake.sent == []


def test_a_password_policy_error_is_shown_in_the_page_language(client: FlaskClient, fake: FakeTransport) -> None:
    detail = [{"field": "password", "code": "POLICY_NOT_MET", "message": "Needs a digit."}]
    fake.on("POST", "/api/v1/users", replying(error_reply(400, "VALIDATION_FAILED", detail)))
    text = body_text(submit(client, lang="fr"))
    assert "Le mot de passe ne respecte pas les règles ci-dessus." in text
    assert "Needs a digit" not in text


@pytest.mark.ac("AC-3")
def test_french_registration_success_is_in_french(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("POST", "/api/v1/users", replying(CREATED))
    text = body_text(submit(client, lang="fr"))
    assert "Votre compte a été créé. Connectez-vous pour continuer." in text
    assert "Your account" not in text


def test_an_unavailable_user_service_shows_the_unavailable_page(client: FlaskClient, fake: FakeTransport) -> None:
    fake.on("POST", "/api/v1/users", replying(error_reply(503, "SERVICE_UNAVAILABLE")))
    response = submit(client)
    assert response.status_code == 503
    assert "Service unavailable" in body_text(response)


@pytest.mark.ac("AC-11")
def test_sign_in_page_shows_the_register_form_beside_the_sign_in_form(client: FlaskClient) -> None:
    """BUG-001: the Sign in and register page holds both forms, each with its own CSRF field and POST target."""
    text = body_text(client.get("/en/sign-in"))
    assert '<form method="post" action="/en/sign-in">' in text
    assert '<form method="post" action="/en/register">' in text
    assert text.count('name="csrf_token"') == 2
    assert '<label for="register-first-name">First name</label>' in text
    assert '<label for="register-last-name">Last name</label>' in text
    assert '<label for="register-date-of-birth">Date of birth</label>' in text
    assert '<label for="register-email">Email</label>' in text
    assert '<label for="register-password">Password</label>' in text
    assert 'name="firstName"' in text and 'name="lastName"' in text and 'name="dateOfBirth"' in text
    assert 'id="register-password-hint"' in text
    assert "Password: 5 to 10 characters, with letters, a digit and a special character." in text
    assert "Create account" in text
    assert "phoneNumber" not in text


@pytest.mark.ac("AC-11")
def test_french_sign_in_page_shows_the_french_register_form(client: FlaskClient) -> None:
    """BUG-001: the register card on the French page uses the mockup text (Auth.dc.html, fr)."""
    text = body_text(client.get("/fr/sign-in"))
    assert 'action="/fr/register"' in text
    assert "Créer un compte" in text
    assert '<label for="register-first-name">Prénom</label>' in text
    assert '<label for="register-date-of-birth">Date de naissance</label>' in text
    assert "Créer le compte" in text


@pytest.mark.ac("AC-13")
def test_register_form_on_the_sign_in_page_posts_to_the_register_handler(
    client: FlaskClient, fake: FakeTransport
) -> None:
    """BUG-001: a submit from the Sign in and register page reaches the same handler and the same success text."""
    fake.on("POST", "/api/v1/users", replying(CREATED))
    token = form_token(client, "/en/sign-in")
    response = client.post(
        "/en/register",
        data={"csrf_token": token, **FORM},
        headers={"Origin": TEST_ORIGIN},
    )
    text = body_text(response)
    assert response.status_code == 200
    assert "Your account has been created. Sign in to continue." in text
    assert fake.calls("POST", "/api/v1/users")[0].body["email"] == "ann@example.com"


@pytest.mark.ac("AC-11")
def test_register_form_on_the_sign_in_page_is_refused_without_a_csrf_token(
    client: FlaskClient, fake: FakeTransport
) -> None:
    """BUG-001: the register form keeps the CSRF check. A post without the token is refused and nothing is sent."""
    fake.on("POST", "/api/v1/users", replying(CREATED))
    form_token(client, "/en/sign-in")
    response = client.post("/en/register", data=FORM, headers={"Origin": TEST_ORIGIN})
    assert response.status_code == 403
    assert "Your account has been created" not in body_text(response)
    assert fake.calls("POST", "/api/v1/users") == []
