"""Entry point: python -m app. Reads the configuration, migrates the database and serves HTTP."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from app.config import ConfigError, Settings
from app.db import MigrationError
from app.factory import create_application
from app.server import create_http_server

logger = logging.getLogger("catalog_booking_service")


def main(argv: Sequence[str] | None = None) -> int:
    del argv  # no command-line options; configuration is in environment variables
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        logging.basicConfig(level=logging.ERROR)
        logger.error("configuration error: %s", exc)
        return 2
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        application = create_application(settings)
    except (MigrationError, OSError) as exc:
        logger.error("start-up failed: %s", type(exc).__name__)
        return 1
    server = create_http_server(application, settings.host, settings.port)
    logger.info("listening on %s:%s", settings.host, server.effective_port)
    try:
        server.run()
    except KeyboardInterrupt:
        logger.info("stopping")
    finally:
        server.close()
    return 0
