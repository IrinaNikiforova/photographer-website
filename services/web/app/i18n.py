"""Page text in English and French (REQ-004 BR-4, ADR-0014 decision 11).

The two dictionaries have the same keys; tests/unit/test_i18n.py checks that. Package names and descriptions are
not in this file: they are shown as entered (REQ-004 BR-5). API error messages are never shown; the page text for
each error is chosen here from the error code (app/error_map.py).
"""

from __future__ import annotations

from typing import Final

LANGUAGES: Final = ("en", "fr")
DEFAULT_LANGUAGE: Final = "en"

MESSAGES: Final[dict[str, dict[str, str]]] = {
    "en": {
        "brand": "Studio Lumière",
        "nav.label": "Main navigation",
        "nav.packages": "Packages",
        "pPortrait": "Portrait",
        "pFamilyHome": "Family at home",
        "pFamilyStudio": "Family in studio",
        "nav.about": "About",
        "nav.sign_in": "Sign in",
        "nav.register": "Register",
        "nav.client_area": "Client area",
        "nav.sign_out": "Sign out",
        "lang.switch": "FR",
        "lang.switch_title": "Read this page in French",
        "common.load_more": "Load more",
        "home.role": "Portrait and family photographer",
        "home.name": "Iryna Nikiforova",
        "home.hero_alt": "Hero photo",
        "home.cta_packages": "Choose a package",
        "about_name": "Iryna Nikiforova",
        "about_portrait_alt": "Photographer portrait",
        "about_bio_1": (
            "Hi, I'm Iryna, a family and portrait photographer based in Ottawa, Ontario. "
            "I specialize in capturing genuine emotions, meaningful connections, and the beauty of everyday moments."
        ),
        "about_bio_2": (
            "I offer family photography sessions in a studio or in the comfort of your own home, "
            "as well as individual portrait sessions. My approach is warm, natural, and personal, "
            "creating a relaxed atmosphere where you can feel comfortable and be yourself in front of the camera."
        ),
        "about_bio_3": (
            "I believe the most beautiful photographs are those that tell a story, reflect your personality, "
            "and capture authentic emotions rather than perfectly posed moments."
        ),
        "about_bio_4": (
            "Whether I'm photographing your family or creating an individual portrait, my goal is to create timeless, "
            "elegant images that you will treasure for years to come."
        ),
        "about_cta_packages": "Choose a package",
        "about_cta_client": "Client area",
        "packages.title": "Photo packages",
        "packages.lead": ("Choose a package. A chosen package can be booked for a day and time you pick."),
        "packages.duration": "Duration",
        "packages.people": "People",
        "packages.people_on_request": "on request",
        "packages.discount": "Discount",
        "packages.discount_percent": "{value}%",
        "packages.discount_fixed": "{value} CAD",
        "packages.price": "{amount} CAD",
        "packages.minutes": "{minutes} min",
        "packages.empty": "No packages are published yet.",
        "packages.sign_in_title": "Available times",
        "packages.sign_in_text": "Sign in to see available times and book a session.",
        "sign_in.title": "Sign in",
        "sign_in.email": "Email",
        "sign_in.password": "Password",
        "sign_in.submit": "Sign in",
        "sign_in.forgot": "Forgot your password? Contact the studio.",
        "sign_in.required": "Enter your e-mail and password.",
        "sign_in.failed": "The e-mail or password is not correct.",
        "sign_in.admin_notice": "Admin tools are not part of this release.",
        "register.title": "Create an account",
        "register.first_name": "First name",
        "register.last_name": "Last name",
        "register.date_of_birth": "Date of birth",
        "register.email": "Email",
        "register.password": "Password",
        "register.password_hint": ("Password: 5 to 10 characters, with letters, a digit and a special character."),
        "register.submit": "Create account",
        "register.success": "Your account has been created. Sign in to continue.",
        "register.required": "Fill in every field.",
        "register.error": "The account could not be created. Check the form and try again.",
        "register.age": "You must be at least 18 years old to register.",
        "register.password_policy": "The password does not meet the rules above.",
        "register.email_invalid": "Enter a valid e-mail address.",
        "register.name_invalid": "Enter a first name and a last name of up to 100 characters.",
        "register.date_invalid": "Enter a valid date of birth.",
        "client.title": "My photo session",
        "client.greeting": "Hello, {name}",
        "client.like": "Like",
        "client.liked": "Liked",
        "client.empty": "No photos are available yet.",
        "client.photo_unavailable": "This photo is not available.",
        "client.back": "Back to the client area",
        "error.not_found_title": "Page not found",
        "error.not_found_text": "The page you asked for does not exist.",
        "error.method_title": "Method not allowed",
        "error.method_text": "This page does not accept that request.",
        "error.server_title": "Something went wrong",
        "error.server_text": "Please try again later.",
        "error.unavailable_title": "Service unavailable",
        "error.unavailable_text": "The service is temporarily unavailable. Please try again later.",
        "error.form_check_text": "The form could not be checked. Reload the page and try again.",
        "error.generic": "Something went wrong. Please try again.",
    },
    "fr": {
        "brand": "Studio Lumière",
        "nav.label": "Navigation principale",
        "nav.packages": "Forfaits",
        "pPortrait": "Portrait",
        "pFamilyHome": "Famille à domicile",
        "pFamilyStudio": "Famille en studio",
        "nav.about": "À propos",
        "nav.sign_in": "Se connecter",
        "nav.register": "S'inscrire",
        "nav.client_area": "Espace client",
        "nav.sign_out": "Se déconnecter",
        "lang.switch": "EN",
        "lang.switch_title": "Lire cette page en anglais",
        "common.load_more": "Voir plus",
        "home.role": "Photographe portrait et famille",
        "home.name": "Iryna Nikiforova",
        "home.hero_alt": "Photo principale",
        "home.cta_packages": "Choisir un forfait",
        "about_name": "Iryna Nikiforova",
        "about_portrait_alt": "Portrait du photographe",
        "about_bio_1": (
            "Bonjour, je suis Iryna, photographe de famille et de portrait basée à Ottawa, en Ontario. "
            "Je me spécialise dans la capture d'émotions sincères, de liens authentiques et de la beauté "
            "des moments du quotidien."
        ),
        "about_bio_2": (
            "Je propose des séances photo de famille en studio ou au confort de votre domicile, ainsi que des séances "
            "portrait individuelles. Mon approche est chaleureuse, naturelle et personnelle : une atmosphère détendue "
            "dans laquelle vous vous sentez à l'aise et pouvez être vous-même devant l'objectif."
        ),
        "about_bio_3": (
            "Je crois que les plus belles photographies sont celles qui racontent une histoire, "
            "reflètent votre "
            "personnalité et capturent des émotions authentiques plutôt que des instants parfaitement posés."
        ),
        "about_bio_4": (
            "Qu'il s'agisse de photographier votre famille ou de réaliser un portrait individuel, mon objectif est de "
            "créer des images intemporelles et élégantes que vous chérirez pendant des années."
        ),
        "about_cta_packages": "Choisir un forfait",
        "about_cta_client": "Espace client",
        "packages.title": "Forfaits photo",
        "packages.lead": (
            "Choisissez un forfait. Le forfait choisi se réserve pour le jour et l'heure de votre choix."
        ),
        "packages.duration": "Durée",
        "packages.people": "Personnes",
        "packages.people_on_request": "sur demande",
        "packages.discount": "Remise",
        "packages.discount_percent": "{value} %",
        "packages.discount_fixed": "{value} CAD",
        "packages.price": "{amount} CAD",
        "packages.minutes": "{minutes} min",
        "packages.empty": "Aucun forfait n'est publié pour le moment.",
        "packages.sign_in_title": "Créneaux disponibles",
        "packages.sign_in_text": "Connectez-vous pour voir les créneaux disponibles et réserver une séance.",
        "sign_in.title": "Se connecter",
        "sign_in.email": "E-mail",
        "sign_in.password": "Mot de passe",
        "sign_in.submit": "Se connecter",
        "sign_in.forgot": "Mot de passe oublié ? Contactez le studio.",
        "sign_in.required": "Saisissez votre adresse e-mail et votre mot de passe.",
        "sign_in.failed": "L'adresse e-mail ou le mot de passe n'est pas correct.",
        "sign_in.admin_notice": "Les outils d'administration ne font pas partie de cette version.",
        "register.title": "Créer un compte",
        "register.first_name": "Prénom",
        "register.last_name": "Nom",
        "register.date_of_birth": "Date de naissance",
        "register.email": "E-mail",
        "register.password": "Mot de passe",
        "register.password_hint": (
            "Mot de passe : de 5 à 10 caractères, avec des lettres, un chiffre et un caractère spécial."
        ),
        "register.submit": "Créer le compte",
        "register.success": "Votre compte a été créé. Connectez-vous pour continuer.",
        "register.required": "Remplissez tous les champs.",
        "register.error": "Le compte n'a pas pu être créé. Vérifiez le formulaire et réessayez.",
        "register.age": "Vous devez avoir au moins 18 ans pour vous inscrire.",
        "register.password_policy": "Le mot de passe ne respecte pas les règles ci-dessus.",
        "register.email_invalid": "Saisissez une adresse e-mail valide.",
        "register.name_invalid": "Saisissez un prénom et un nom de 100 caractères au maximum.",
        "register.date_invalid": "Saisissez une date de naissance valide.",
        "client.title": "Ma séance photo",
        "client.greeting": "Bonjour, {name}",
        "client.like": "J'aime",
        "client.liked": "Aimé",
        "client.empty": "Aucune photo n'est disponible pour le moment.",
        "client.photo_unavailable": "Cette photo n'est pas disponible.",
        "client.back": "Retour à l'espace client",
        "error.not_found_title": "Page introuvable",
        "error.not_found_text": "La page demandée n'existe pas.",
        "error.method_title": "Méthode non autorisée",
        "error.method_text": "Cette page n'accepte pas cette requête.",
        "error.server_title": "Une erreur s'est produite",
        "error.server_text": "Veuillez réessayer plus tard.",
        "error.unavailable_title": "Service indisponible",
        "error.unavailable_text": "Le service est momentanément indisponible. Veuillez réessayer plus tard.",
        "error.form_check_text": "Le formulaire n'a pas pu être vérifié. Rechargez la page et réessayez.",
        "error.generic": "Une erreur s'est produite. Veuillez réessayer.",
    },
}


def translate(language: str, key: str, **values: str | int) -> str:
    """Return the text for a key in a language, with placeholders filled. Unknown keys raise KeyError."""
    text = MESSAGES[language][key]
    return text.format(**values) if values else text


def is_supported(language: str) -> bool:
    return language in LANGUAGES
