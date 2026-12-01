"""Nagemaakt: homeassistant.components.climate (native temperatuur-API zoals 2026.11)."""
from enum import IntFlag, StrEnum

from ...helpers.entity import Entity


class HVACMode(StrEnum):
    OFF = "off"
    HEAT = "heat"
    COOL = "cool"
    HEAT_COOL = "heat_cool"
    AUTO = "auto"


class ClimateEntityFeature(IntFlag):
    TARGET_TEMPERATURE = 1
    TURN_OFF = 128
    TURN_ON = 256


VERBODEN = {"current_temperature", "target_temperature", "temperature_unit",
            "_attr_current_temperature", "_attr_target_temperature", "_attr_temperature_unit"}


class ClimateEntity(Entity):
    platform_domain = "climate"
    _attr_current_humidity = None
    _attr_hvac_mode = None
    _attr_native_current_temperature = None
    _attr_native_target_temperature = None
    _attr_target_temperature_step = None

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        oud = VERBODEN & set(vars(cls))
        assert not oud, f"{cls.__name__} gebruikt de oude API: {oud}"

    def toestand(self):
        assert self._attr_hvac_mode in self._attr_hvac_modes
        return self._attr_hvac_mode.value

    def attributen(self):
        a = {"current_temperature": self._attr_native_current_temperature,
             "temperature": self._attr_native_target_temperature,
             "current_humidity": self._attr_current_humidity,
             "hvac_modes": [m.value for m in self._attr_hvac_modes],
             "min_temp": self._attr_min_temp, "max_temp": self._attr_max_temp}
        a.update(self.extra_state_attributes or {})
        return a
