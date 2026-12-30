"""Builds the application: database migrations, the user-service client, the slot grid and the routes."""

from __future__ import annotations

from flask import Flask

from app.config import Settings
from app.context import SERVICES_KEY, Services
from app.db import Database
from app.routes import close_db, register_routes
from app.slots import SlotGrid
from app.user_client import UserDirectory, UserServiceClient
from app.web import create_web_app


def create_application(settings: Settings, directory: UserDirectory | None = None) -> Flask:
    """Open and migrate the database, then return the Flask application.

    directory is injected by tests. In production it is the HTTP client for user-service.
    """
    database = Database(settings.db_path, settings.sqlite_busy_timeout_ms)
    database.migrate()
    client: UserDirectory = directory or UserServiceClient(
        settings.user_service_base_url,
        connect_timeout_s=settings.user_service_connect_timeout_s,
        total_timeout_s=settings.user_service_timeout_s,
    )
    grid = SlotGrid(
        time_zone_name=settings.slot_time_zone,
        opening_time=settings.slot_opening_time,
        last_start_time=settings.slot_last_start_time,
    )
    app = create_web_app()
    app.extensions[SERVICES_KEY] = Services(database=database, directory=client, grid=grid)
    app.teardown_appcontext(close_db)
    register_routes(app)
    return app
