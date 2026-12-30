"""Entry point: python -m app

Exit codes: 0 normal stop, 2 invalid configuration (including a missing WEB_SECRET_KEY outside development).
Local run: WEB_APP_ENV=development python -m app (generates a key for this process; sessions end on restart).
"""

from __future__ import annotations

import logging

from app.config import ConfigError, load_settings
from app.factory import create_app
from app.server import create_http_server

logger = logging.getLogger("web")
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def main() -> int:
    # Logging starts at INFO so that a configuration error is visible; WEB_LOG_LEVEL applies after it is validated.
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    try:
        settings = load_settings()
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return 2
    logging.getLogger().setLevel(settings.log_level)
    if settings.secret_key_generated:
        logger.warning("WEB_SECRET_KEY is not set: a key was generated for this development run only")
    application = create_app(settings)
    server = create_http_server(application, settings.host, settings.port)
    logger.info(
        "web listening on %s:%d (env=%s, cookie_secure=%s)",
        settings.host,
        settings.port,
        settings.app_env,
        settings.cookie_secure,
    )
    try:
        server.run()
    except KeyboardInterrupt:
        logger.info("Shutting down")
    finally:
        server.close()
    return 0
