"""Entry point: python -m app

Exit codes: 0 normal stop, 1 database refused (schema newer than this code or migration failure),
2 invalid configuration, including a missing seed password when the seed admin account must be created.
"""

from __future__ import annotations

import logging

from app.config import ConfigError, load_settings
from app.db import MigrationError
from app.factory import create_application
from app.server import create_http_server

logger = logging.getLogger("user_service")
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def main() -> int:
    # Logging starts at INFO so that a configuration error is visible; LOG_LEVEL applies after it is validated.
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    try:
        settings = load_settings()
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return 2
    logging.getLogger().setLevel(settings.log_level)
    try:
        application = create_application(settings)
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return 2
    except MigrationError as exc:
        logger.error("Refusing to start: %s", exc)
        return 1
    server = create_http_server(application, settings.host, settings.port)
    logger.info(
        "user-service listening on %s:%d (env=%s)",
        settings.host,
        settings.port,
        settings.app_env,
    )
    try:
        server.run()
    except KeyboardInterrupt:
        logger.info("Shutting down")
    finally:
        server.close()
    return 0
