"""Per kamer: het dauwpunt en het doel met de reden."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WarmtepompConfigEntry
from .entiteit import KamerEntiteit
from .kamers import KamerRegeling


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarmtepompConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    regeling = entry.runtime_data
    nieuw: list[SensorEntity] = []
    for k in regeling.kamers:
        if k.cfg.get("temp") and k.cfg.get("vocht"):
            nieuw.append(Dauwpunt(regeling, entry.entry_id, k.nr))
        if k.regelt:
            nieuw.append(Doel(regeling, entry.entry_id, k.nr))
    async_add_entities(nieuw)


class Dauwpunt(KamerEntiteit, SensorEntity):
    """Het dauwpunt in de kamer, uit temperatuur en vocht."""

    _attr_translation_key = "dauwpunt"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:water-thermometer"

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int) -> None:
        super().__init__(regeling, entry_id, nr, "dauwpunt")
        self._ververs()

    @callback
    def _ververs(self) -> None:
        self._attr_native_value = self.kamer.dauwpunt


class Doel(KamerEntiteit, SensorEntity):
    """Wat de kamer nu vraagt, met de reden. Bij Uit: de bodemtemperatuur."""

    _attr_translation_key = "doel"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:home-thermometer-outline"

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int) -> None:
        super().__init__(regeling, entry_id, nr, "doel")
        self._ververs()

    @callback
    def _ververs(self) -> None:
        k = self.kamer
        self._attr_native_value = k.doel
        self._attr_extra_state_attributes = {"reden": k.reden}
