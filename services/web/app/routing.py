"""URL converters. The language segment accepts only supported languages (REQ-004 BR-2); other prefixes are 404."""

from __future__ import annotations

from werkzeug.routing import BaseConverter

from app.i18n import LANGUAGES


class LanguageConverter(BaseConverter):
    """Matches exactly "en" or "fr" as one path segment."""

    regex = "|".join(LANGUAGES)
