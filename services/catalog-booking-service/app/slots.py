"""Slot grid (design section 6.3; REQ-003 BR-22, BR-23; owner decisions Q10 and the 2026-12-01 answers).

Slots are computed, never stored. Each slot is one whole 60-minute period. Starts are on the hour, from the
opening hour to the last start hour (inclusive) in the configured local time zone. The UTC instant of a start is
computed from the local time with the zone rules for that date, so daylight saving changes are handled.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.timeutil import SLOT_DURATION_MINUTES

SLOT_LENGTH: timedelta = timedelta(minutes=SLOT_DURATION_MINUTES)


def slot_end(start: datetime) -> datetime:
    return start + SLOT_LENGTH


def intervals_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open interval overlap: [start, end) intervals overlap when each starts before the other ends."""
    return start_a < end_b and start_b < end_a


@dataclass(frozen=True)
class SlotGrid:
    time_zone_name: str
    opening_time: time
    last_start_time: time

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.time_zone_name)

    @property
    def first_hour(self) -> int:
        return self.opening_time.hour

    @property
    def last_start_hour(self) -> int:
        return self.last_start_time.hour

    def start_for(self, day: date, hour: int) -> datetime:
        """The UTC instant of the slot that starts at the given local hour on the given local date."""
        local = datetime(day.year, day.month, day.day, hour, 0, 0, tzinfo=self.zone)
        return local.astimezone(UTC)

    def day_starts(self, day: date) -> list[datetime]:
        """All slot starts of one local calendar day, in UTC, in order."""
        return [self.start_for(day, hour) for hour in range(self.first_hour, self.last_start_hour + 1)]

    def is_grid_start(self, instant: datetime) -> bool:
        """True when the instant is exactly a slot start of this grid (AC-36, AC-42)."""
        if instant.tzinfo is None:
            return False
        utc = instant.astimezone(UTC)
        local = utc.astimezone(self.zone)
        if local.minute != 0 or local.second != 0 or local.microsecond != 0:
            return False
        if not self.first_hour <= local.hour <= self.last_start_hour:
            return False
        return self.start_for(local.date(), local.hour) == utc
