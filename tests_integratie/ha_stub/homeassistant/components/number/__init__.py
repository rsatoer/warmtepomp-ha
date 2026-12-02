"""Nagemaakt: homeassistant.components.number."""
from enum import StrEnum

from ...helpers.entity import Entity


class NumberMode(StrEnum):
    AUTO = "auto"
    BOX = "box"
    SLIDER = "slider"


class NumberEntity(Entity):
    platform_domain = "number"
    _attr_native_value = None
    _attr_entity_category = None

    def toestand(self):
        v = self._attr_native_value
        assert v is None or self._attr_native_min_value <= v <= self._attr_native_max_value, v
        return None if v is None else str(v)

    def attributen(self):
        return {"min": self._attr_native_min_value, "max": self._attr_native_max_value,
                "step": self._attr_native_step, "mode": str(self._attr_mode),
                "unit_of_measurement": self._attr_native_unit_of_measurement}
