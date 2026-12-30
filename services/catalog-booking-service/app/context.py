"""The objects a request handler needs: database, user-service directory and slot grid."""

from __future__ import annotations

from dataclasses import dataclass

from app.db import Database
from app.slots import SlotGrid
from app.user_client import UserDirectory

SERVICES_KEY = "catalog_booking_services"


@dataclass(frozen=True)
class Services:
    database: Database
    directory: UserDirectory
    grid: SlotGrid
