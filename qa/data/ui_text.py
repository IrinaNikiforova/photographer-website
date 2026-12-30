"""Visible texts of the web site (services/web) in each language, used by the UI tests.

The values are copied from services/web/app/i18n.py and the templates. They are the text a visitor sees (REQ-004
BR-4 and AC-3). A copy that differs from the site fails the UI tests on purpose: the wording is part of the contract
with the visitor. Update this file when the wording changes on purpose.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

Lang = Literal["en", "fr"]


@dataclass(frozen=True)
class SiteText:
    lang: str
    # Header
    nav_sign_in: str
    nav_register: str
    nav_sign_out: str
    nav_client_area: str
    # Switch to the other language. The link text is the other language's code (lang.switch).
    language_switch: str
    # Sign-in card
    sign_in_heading: str
    sign_in_email: str
    sign_in_password: str
    sign_in_submit: str
    forgot_password: str
    # Registration card (same form on the sign-in page and on the register page)
    register_heading: str
    register_first_name: str
    register_last_name: str
    register_date_of_birth: str
    register_email: str
    register_password: str
    register_password_hint: str
    register_submit: str
    # Client area
    client_heading: str
    # Messages (page-language messages, REQ-004 AC-12 to AC-15 and AC-17)
    msg_sign_in_failed: str
    msg_register_success: str
    msg_register_required: str
    msg_register_age: str
    msg_register_password_policy: str
    msg_register_error: str


EN: Final = SiteText(
    lang="en",
    nav_sign_in="Sign in",
    nav_register="Register",
    nav_sign_out="Sign out",
    nav_client_area="Client area",
    language_switch="FR",
    sign_in_heading="Sign in",
    sign_in_email="Email",
    sign_in_password="Password",
    sign_in_submit="Sign in",
    forgot_password="Forgot your password? Contact the studio.",
    register_heading="Create an account",
    register_first_name="First name",
    register_last_name="Last name",
    register_date_of_birth="Date of birth",
    register_email="Email",
    register_password="Password",
    register_password_hint="Password: 5 to 10 characters, with letters, a digit and a special character.",
    register_submit="Create account",
    client_heading="My photo session",
    msg_sign_in_failed="The e-mail or password is not correct.",
    msg_register_success="Your account has been created. Sign in to continue.",
    msg_register_required="Fill in every field.",
    msg_register_age="You must be at least 18 years old to register.",
    msg_register_password_policy="The password does not meet the rules above.",
    msg_register_error="The account could not be created. Check the form and try again.",
)

FR: Final = SiteText(
    lang="fr",
    nav_sign_in="Se connecter",
    nav_register="S'inscrire",
    nav_sign_out="Se déconnecter",
    nav_client_area="Espace client",
    language_switch="EN",
    sign_in_heading="Se connecter",
    sign_in_email="E-mail",
    sign_in_password="Mot de passe",
    sign_in_submit="Se connecter",
    forgot_password="Mot de passe oublié ? Contactez le studio.",
    register_heading="Créer un compte",
    register_first_name="Prénom",
    register_last_name="Nom",
    register_date_of_birth="Date de naissance",
    register_email="E-mail",
    register_password="Mot de passe",
    register_password_hint="Mot de passe : de 5 à 10 caractères, avec des lettres, un chiffre et un caractère spécial.",
    register_submit="Créer le compte",
    client_heading="Ma séance photo",
    msg_sign_in_failed="L'adresse e-mail ou le mot de passe n'est pas correct.",
    msg_register_success="Votre compte a été créé. Connectez-vous pour continuer.",
    msg_register_required="Remplissez tous les champs.",
    msg_register_age="Vous devez avoir au moins 18 ans pour vous inscrire.",
    msg_register_password_policy="Le mot de passe ne respecte pas les règles ci-dessus.",
    msg_register_error="Le compte n'a pas pu être créé. Vérifiez le formulaire et réessayez.",
)

TEXTS: Final[dict[str, SiteText]] = {"en": EN, "fr": FR}


def text_for(lang: Lang) -> SiteText:
    """The visible texts for one language."""
    return TEXTS[lang]
