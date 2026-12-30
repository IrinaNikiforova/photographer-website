"""Builds the application: database, migrations, seed admin, services and routes."""

from __future__ import annotations

from flask import Flask

from app.accounts import AccountService
from app.config import Settings
from app.context import ServiceDeps
from app.db import Database
from app.lookups import LookupService
from app.routes import Services, register_routes
from app.security import PasswordHashingService
from app.seed import seed_admin_account
from app.sessions import SessionService
from app.util import Clock, utc_now
from app.web import create_web_app


def create_application(settings: Settings, clock: Clock = utc_now) -> Flask:
    """Open (and migrate) the database, seed the admin account if needed, and return the Flask application.

    Raises ConfigError when the seed admin account must be created but no seed password is available,
    and MigrationError when the database cannot be migrated safely.
    """
    db = Database(settings.db_path, settings.sqlite_busy_timeout_ms)
    db.initialise()
    hasher = PasswordHashingService(
        memory_kib=settings.argon2_memory_kib,
        time_cost=settings.argon2_time_cost,
        parallelism=settings.argon2_parallelism,
        workers=settings.hash_workers,
    )
    deps = ServiceDeps(db=db, hasher=hasher, clock=clock, token_ttl_seconds=settings.token_ttl_seconds)
    seed_admin_account(deps, settings)
    services = Services(
        db=db,
        accounts=AccountService(deps),
        sessions=SessionService(deps),
        lookups=LookupService(deps),
    )
    app = create_web_app()
    register_routes(app, services)
    return app
