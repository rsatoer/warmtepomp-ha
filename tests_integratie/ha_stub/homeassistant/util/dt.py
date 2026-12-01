"""Nagemaakt: homeassistant.util.dt met een klok die de test kan zetten."""
from datetime import UTC, datetime

NU = [datetime(2026, 12, 2, 9, 0, tzinfo=UTC)]


def utcnow() -> datetime:
    return NU[0]
