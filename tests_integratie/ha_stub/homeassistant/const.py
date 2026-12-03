"""Nagemaakt: homeassistant.const (alleen wat de integratie gebruikt)."""
from enum import StrEnum


class Platform(StrEnum):
    CLIMATE = "climate"
    SENSOR = "sensor"
    SELECT = "select"
    NUMBER = "number"
    BUTTON = "button"


class EntityCategory(StrEnum):
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"


class UnitOfTemperature(StrEnum):
    CELSIUS = "°C"


PERCENTAGE = "%"
ATTR_TEMPERATURE = "temperature"
STATE_ON = "on"
STATE_OFF = "off"
STATE_HOME = "home"
STATE_UNKNOWN = "unknown"
STATE_UNAVAILABLE = "unavailable"
