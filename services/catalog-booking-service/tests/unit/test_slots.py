"""Unit tests for the slot grid, time zone handling and slot occupancy (design 6.3; REQ-003 BR-22, BR-23).

AC-36 and AC-42 (grid starts) are tested here as pure rules; the API tests check the same rules through HTTP.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, timezone

import pytest

from app.slots import SlotGrid, intervals_overlap, slot_end
from tests.support import DEFAULT_GRID

WINTER = date(2027, 1, 18)  # Eastern Standard Time, UTC-5
SUMMER = date(2027, 7, 12)  # Eastern Daylight Time, UTC-4


def _utc(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)


@pytest.mark.ac("BR-22", "AC-42")
def test_grid_has_eight_starts_from_eight_to_fifteen_local_time() -> None:
    starts = DEFAULT_GRID.day_starts(WINTER)
    assert len(starts) == 8
    assert starts[0] == _utc("2027-01-18T13:00:00")  # 08:00 EST
    assert starts[-1] == _utc("2027-01-18T20:00:00")  # 15:00 EST; the last slot runs to 16:00


@pytest.mark.ac("BR-22")
def test_utc_instant_of_a_local_start_follows_daylight_saving() -> None:
    assert DEFAULT_GRID.start_for(WINTER, 8) == _utc("2027-01-18T13:00:00")
    assert DEFAULT_GRID.start_for(SUMMER, 8) == _utc("2027-07-12T12:00:00")  # EDT: UTC-4


@pytest.mark.ac("AC-36")
@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        ("2027-01-18T13:00:00", True),  # 08:00 EST
        ("2027-01-18T20:00:00", True),  # 15:00 EST, last start
        ("2027-01-18T21:00:00", False),  # 16:00 EST: not a start
        ("2027-01-18T12:00:00", False),  # 07:00 EST: before the grid
        ("2027-01-18T13:30:00", False),  # 08:30 EST: off the hour
        ("2027-01-18T13:00:01", False),  # a second after the hour
        ("2027-07-12T12:00:00", True),  # 08:00 EDT
        ("2027-07-12T13:00:00", True),  # 09:00 EDT
        ("2027-07-12T11:00:00", False),  # 07:00 EDT
    ],
)
def test_is_grid_start(instant: str, expected: bool) -> None:
    assert DEFAULT_GRID.is_grid_start(_utc(instant)) is expected


@pytest.mark.ac("AC-36")
def test_offset_timestamps_are_compared_as_instants() -> None:
    offset = timezone(timedelta(hours=-5))
    assert DEFAULT_GRID.is_grid_start(datetime(2027, 1, 18, 8, 0, tzinfo=offset))
    assert not DEFAULT_GRID.is_grid_start(datetime(2027, 1, 18, 8, 30, tzinfo=offset))


def test_naive_datetime_is_never_a_grid_start() -> None:
    assert not DEFAULT_GRID.is_grid_start(datetime(2027, 1, 18, 13, 0))


def test_custom_grid_bounds_are_respected() -> None:
    narrow = SlotGrid(time_zone_name="America/Toronto", opening_time=time(9), last_start_time=time(10))
    assert [start.hour for start in narrow.day_starts(WINTER)] == [14, 15]
    assert not narrow.is_grid_start(_utc("2027-01-18T13:00:00"))


@pytest.mark.ac("AC-37", "BR-23")
def test_a_slot_is_one_whole_hour_and_adjacent_slots_do_not_overlap() -> None:
    start = _utc("2027-01-18T13:00:00")
    assert slot_end(start) == _utc("2027-01-18T14:00:00")
    assert not intervals_overlap(start, slot_end(start), slot_end(start), slot_end(slot_end(start)))


@pytest.mark.ac("AC-37", "BR-23")
def test_same_start_overlaps_and_partial_overlap_is_detected() -> None:
    start = _utc("2027-01-18T13:00:00")
    assert intervals_overlap(start, slot_end(start), start, slot_end(start))
    later = start + timedelta(minutes=30)
    assert intervals_overlap(start, slot_end(start), later, later + timedelta(hours=1))


def test_day_starts_are_utc_aware() -> None:
    assert all(start.tzinfo is not None for start in DEFAULT_GRID.day_starts(SUMMER))
    assert DEFAULT_GRID.day_starts(date(2027, 1, 18))[0].astimezone(UTC).hour == 13
