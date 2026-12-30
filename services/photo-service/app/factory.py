"""Builds the application: database, migrations, storage, user-service client, services and routes."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from flask import Flask

from app.auth import Authenticator
from app.config import Settings
from app.db import Database
from app.maintenance import sweep_orphans
from app.routes import Services, register_routes
from app.service import PhotoService
from app.storage import PhotoFileStore
from app.userclient import UserServiceClient
from app.util import Clock, utc_now
from app.web import create_web_app
from app.workers import BoundedWorkers

logger = logging.getLogger("photo_service.factory")


@dataclass
class Runtime:
    """The application and the resources its background work needs (the orphan sweeper, the pool)."""

    app: Flask
    db: Database
    store: PhotoFileStore
    workers: BoundedWorkers


def build_runtime(settings: Settings, clock: Clock = utc_now) -> Runtime:
    """Open and migrate the database, prepare the storage directory, sweep orphans and wire the services.

    Raises MigrationError when the database cannot be migrated safely and StorageError when the photo directory is
    not usable. Both stop the start-up before the server binds.
    """
    db = Database(settings.db_path, settings.sqlite_busy_timeout_ms)
    db.initialise()
    store = PhotoFileStore(settings.storage_dir)
    store.ensure_directory()
    removed = sweep_orphans(db, store, time.time())
    logger.info("Start-up orphan sweep removed %d file(s)", removed)
    users = UserServiceClient(
        settings.user_service_base_url,
        settings.user_service_connect_timeout_s,
        settings.user_service_timeout_s,
    )
    workers = BoundedWorkers(settings.upload_workers)
    photos = PhotoService(db=db, store=store, workers=workers, users=users, clock=clock)
    services = Services(db=db, auth=Authenticator(users), photos=photos)
    app = create_web_app()
    register_routes(app, services)
    return Runtime(app=app, db=db, store=store, workers=workers)


def create_application(settings: Settings, clock: Clock = utc_now) -> Flask:
    """The Flask application only (tests and callers that do not need the background resources)."""
    return build_runtime(settings, clock).app
