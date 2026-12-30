"""Entry point: python -m app

Exit codes: 0 normal stop, 1 database refused (schema newer than this code or migration failure), 2 invalid
configuration, 3 photo storage directory not usable.
"""

from __future__ import annotations

import logging

from app.config import ConfigError, load_settings
from app.db import MigrationError
from app.factory import build_runtime
from app.maintenance import OrphanSweeper
from app.server import create_http_server
from app.storage import StorageError

logger = logging.getLogger("photo_service")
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
        runtime = build_runtime(settings)
    except MigrationError as exc:
        logger.error("Refusing to start: %s", exc)
        return 1
    except StorageError as exc:
        logger.error("Refusing to start: %s", exc)
        return 3
    sweeper = OrphanSweeper(runtime.db, runtime.store)
    sweeper.start()
    server = create_http_server(runtime.app, settings.host, settings.port)
    logger.info("photo-service listening on %s:%d", settings.host, settings.port)
    try:
        server.run()
    except KeyboardInterrupt:
        logger.info("Shutting down")
    finally:
        server.close()
        sweeper.stop()
        runtime.workers.close()
    return 0
