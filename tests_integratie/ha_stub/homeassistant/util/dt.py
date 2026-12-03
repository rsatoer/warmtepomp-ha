"""Nagemaakt: homeassistant.util.dt met een klok die de test kan zetten."""
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

NU = [datetime(2026, 12, 2, 9, 0, tzinfo=UTC)]
DEFAULT_TIME_ZONE = ZoneInfo("Europe/Amsterdam")


def utcnow() -> datetime:
    return NU[0]


def now() -> datetime:
    return NU[0].astimezone(DEFAULT_TIME_ZONE)


def as_local(moment: datetime) -> datetime:
    return moment.astimezone(DEFAULT_TIME_ZONE)
