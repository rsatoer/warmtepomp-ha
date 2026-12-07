"""De stand van de onderdelen Kamers, Woonkamer en Meldingen: Uit, Meekijken of Regelen."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import WarmtepompConfigEntry
from .const import STANDEN
from .entiteit import apparaat_integratie
from .kamers import KamerRegeling
from .meldingen import Meldingen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarmtepompConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([
        StandKamers(entry.runtime_data, entry.entry_id),
        StandWoonkamer(entry.runtime_data, entry.entry_id),
        StandMeldingen(entry.runtime_data.meldingen, entry.entry_id),
        StandBoiler(entry.runtime_data.boiler, entry.entry_id),
    ])


class StandKamers(RestoreEntity, SelectEntity):
    """Uit: niets naar de controller. Meekijken en Regelen: wel.

    De controller beslist met zijn eigen instelling Regeling (Woonkamer of Per
    kamer) of hij er iets mee doet. Klopt die niet bij deze stand, dan
    verschijnt er een waarschuwing bij Reparaties.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "stand_kamers"
    _attr_options = list(STANDEN)
    _attr_icon = "mdi:home-thermometer"

    def __init__(self, regeling: KamerRegeling, entry_id: str) -> None:
        self.regeling = regeling
        self._attr_unique_id = f"{entry_id}_stand_kamers"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._attr_current_option = regeling.stand

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        vorige = await self.async_get_last_state()
        if vorige is not None and vorige.state in STANDEN:
            self.regeling.zet_stand(vorige.state)
        self._attr_current_option = self.regeling.stand
        self.async_on_remove(self.regeling.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        if self._attr_current_option != self.regeling.stand:
            self._attr_current_option = self.regeling.stand
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        self.regeling.zet_stand(option)
        self._attr_current_option = self.regeling.stand
        self.async_write_ha_state()


class StandWoonkamer(RestoreEntity, SelectEntity):
    """Uit: niets. Meekijken: uitrekenen en vergelijken. Regelen: de woonkamer
    gaat echt naar de UVR; de oude automatiseringen horen dan uit te staan."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "stand_woonkamer"
    _attr_options = list(STANDEN)
    _attr_icon = "mdi:sofa"

    def __init__(self, regeling: KamerRegeling, entry_id: str) -> None:
        self.regeling = regeling
        self._attr_unique_id = f"{entry_id}_stand_woonkamer"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._attr_current_option = regeling.stand_woonkamer

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        vorige = await self.async_get_last_state()
        if vorige is not None and vorige.state in STANDEN:
            self.regeling.zet_stand_woonkamer(vorige.state)
        self._attr_current_option = self.regeling.stand_woonkamer
        self.async_on_remove(self.regeling.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        if self._attr_current_option != self.regeling.stand_woonkamer:
            self._attr_current_option = self.regeling.stand_woonkamer
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        self.regeling.zet_stand_woonkamer(option)
        self._attr_current_option = self.regeling.stand_woonkamer
        self.async_write_ha_state()


class StandMeldingen(RestoreEntity, SelectEntity):
    """Uit: geen meldingen. Meekijken: wat van de controller komt alleen tonen
    (de oude automatisering verstuurt het), kamers en vakantie wel versturen.
    Regelen: alles versturen; de oude automatisering hoort dan uit te staan."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "stand_meldingen"
    _attr_options = list(STANDEN)
    _attr_icon = "mdi:bell-cog-outline"

    def __init__(self, meldingen: Meldingen, entry_id: str) -> None:
        self.meldingen = meldingen
        self._attr_unique_id = f"{entry_id}_stand_meldingen"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._attr_current_option = meldingen.stand

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        vorige = await self.async_get_last_state()
        if vorige is not None and vorige.state in STANDEN:
            self.meldingen.zet_stand(vorige.state)
        self._attr_current_option = self.meldingen.stand
        self.async_on_remove(self.meldingen.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        if self._attr_current_option != self.meldingen.stand:
            self._attr_current_option = self.meldingen.stand
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        self.meldingen.zet_stand(option)
        self._attr_current_option = self.meldingen.stand
        self.async_write_ha_state()


class StandBoiler(StandMeldingen):
    """Uit: niets. Meekijken: rekenen en tonen (de oude automatisering zet de
    controller). Regelen: de integratie zet het plan op de controller."""

    _attr_translation_key = "stand_boiler"
    _attr_icon = "mdi:water-boiler"

    def __init__(self, boiler, entry_id: str) -> None:  # noqa: ANN001
        super().__init__(boiler, entry_id)
        self._attr_unique_id = f"{entry_id}_stand_boiler"
