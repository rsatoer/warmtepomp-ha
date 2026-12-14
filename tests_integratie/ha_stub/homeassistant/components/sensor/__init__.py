"""Nagemaakt: homeassistant.components.sensor."""
from enum import StrEnum

from ...helpers.entity import Entity


class SensorDeviceClass(StrEnum):
    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"
    ENUM = "enum"


class SensorStateClass(StrEnum):
    MEASUREMENT = "measurement"


class SensorEntity(Entity):
    platform_domain = "sensor"
    _attr_native_value = None
    _attr_device_class = None
    _attr_state_class = None
    _attr_native_unit_of_measurement = None
    _attr_suggested_display_precision = None
    _attr_options = None

    def toestand(self):
        return None if self._attr_native_value is None else str(self._attr_native_value)

    def attributen(self):
        a = {"unit_of_measurement": self._attr_native_unit_of_measurement}
        if self._attr_device_class:
            a["device_class"] = str(self._attr_device_class)
        if self._attr_options:
            a["options"] = list(self._attr_options)
        a.update(self.extra_state_attributes or {})
        return a
