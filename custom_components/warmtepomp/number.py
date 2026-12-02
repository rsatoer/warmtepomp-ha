"""Instellingen die je op het dashboard kunt verschuiven.

Per kamer: comfort, laag en toeslag. Voor het hele huis: de vakantietemperatuur.
Ze vervangen de helpers van de woonkamer (input_number). Een wijziging wordt
meteen bewaard in de instellingen van de integratie (zelfde waarden als in
Configureren), zonder herladen.
"""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WarmtepompConfigEntry
from .const import G_COMFORT, G_LAAG, G_TOESLAG, K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP, TEMP_MAX, TEMP_MIN
from .entiteit import KamerEntiteit, apparaat_integratie
from .kamers import KamerRegeling

SOORTEN = (
    # sleutel, minimum, maximum, standaard
    (G_COMFORT, TEMP_MIN, TEMP_MAX, 20.0),
    (G_LAAG, TEMP_MIN, TEMP_MAX, 18.0),
    (G_TOESLAG, 0.0, 3.0, 0.0),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarmtepompConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    regeling = entry.runtime_data
    nieuw: list[NumberEntity] = [VakantieTemperatuur(regeling, entry.entry_id)]
    for k in regeling.kamers:
        if k.regelt:
            nieuw += [KamerGetal(regeling, entry.entry_id, k.nr, *soort) for soort in SOORTEN]
    async_add_entities(nieuw)


class KamerGetal(KamerEntiteit, NumberEntity):
    """Comfort, laag of toeslag van één kamer."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int, sleutel: str,
                 minimum: float, maximum: float, standaard: float) -> None:
        super().__init__(regeling, entry_id, nr, sleutel)
        self.sleutel = sleutel
        self.standaard = standaard
        self._attr_translation_key = sleutel
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._ververs()

    @callback
    def _ververs(self) -> None:
        waarde = self.kamer.cfg.get(self.sleutel)
        self._attr_native_value = float(waarde) if waarde is not None else self.standaard

    async def async_set_native_value(self, value: float) -> None:
        self.regeling.zet_instelling(self.nr, self.sleutel, float(value))
        self._ververs()
        self.async_write_ha_state()


class VakantieTemperatuur(NumberEntity):
    """De vakantietemperatuur voor alle kamers die regelen."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "vakantie_temp"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.5
    _attr_native_min_value = TEMP_MIN
    _attr_native_max_value = 20.0
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_icon = "mdi:airplane"

    def __init__(self, regeling: KamerRegeling, entry_id: str) -> None:
        self.regeling = regeling
        self._attr_unique_id = f"{entry_id}_vakantie_temp"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.regeling.luister(self._bijwerken))

    @callback
    def _ververs(self) -> None:
        self._attr_native_value = float(self.regeling.cfg.get(K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP))

    @callback
    def _bijwerken(self) -> None:
        oud = self._attr_native_value
        self._ververs()
        if self._attr_native_value != oud:
            self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        self.regeling.zet_instelling(None, K_VAKANTIE_TEMP, float(value))
        self._ververs()
        self.async_write_ha_state()
