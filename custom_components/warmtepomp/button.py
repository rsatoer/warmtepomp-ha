"""Knoppen: een testmelding, bevestigen, en de leerpunten van de boiler wissen."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WarmtepompConfigEntry
from .entiteit import apparaat_integratie
from .meldingen import Meldingen


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarmtepompConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    meldingen = entry.runtime_data.meldingen
    async_add_entities([
        Testmelding(meldingen, entry.entry_id),
        Bevestigen(meldingen, entry.entry_id),
        LeerpuntenWissen(entry.runtime_data.boiler, entry.entry_id),
    ])


class _Knop(ButtonEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, meldingen: Meldingen, entry_id: str, soort: str) -> None:
        self.meldingen = meldingen
        self._attr_unique_id = f"{entry_id}_{soort}"
        self._attr_device_info = apparaat_integratie(entry_id)


class Testmelding(_Knop):
    """Meteen een melding naar telefoon, dashboard en alle speakers (ook in de stille uren)."""

    _attr_translation_key = "testmelding"
    _attr_icon = "mdi:bell-ring-outline"

    def __init__(self, meldingen: Meldingen, entry_id: str) -> None:
        super().__init__(meldingen, entry_id, "testmelding")

    async def async_press(self) -> None:
        await self.meldingen.async_test()


class Bevestigen(_Knop):
    """Wat nog op de speakers wacht vervalt, en de buzzer van de controller gaat uit."""

    _attr_translation_key = "bevestigen"
    _attr_icon = "mdi:bell-check-outline"

    def __init__(self, meldingen: Meldingen, entry_id: str) -> None:
        super().__init__(meldingen, entry_id, "bevestigen")

    async def async_press(self) -> None:
        await self.meldingen.async_bevestig()


class LeerpuntenWissen(ButtonEntity):
    """Wat de boiler geleerd heeft weer op nul (de gemeten laadduur blijft)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "leerpunten_wissen"
    _attr_icon = "mdi:eraser"

    def __init__(self, boiler, entry_id: str) -> None:  # noqa: ANN001
        self.boiler = boiler
        self._attr_unique_id = f"{entry_id}_leerpunten_wissen"
        self._attr_device_info = apparaat_integratie(entry_id)

    async def async_press(self) -> None:
        self.boiler.wis_leerpunten()
