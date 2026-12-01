"""Gedeelde basis voor de entiteiten van de integratie."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .kamers import Kamer, KamerRegeling


def apparaat_integratie(entry_id: str) -> DeviceInfo:
    """Het apparaat Warmtepomp: de stand van de onderdelen."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Warmtepomp",
        manufacturer="Zelfbouw",
        model="Integratie",
    )


def apparaat_kamer(entry_id: str, kamer: Kamer) -> DeviceInfo:
    """Eén apparaat per kamer, zodat je het een ruimte kunt geven."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_g{kamer.nr}")},
        name=f"Warmtepomp {kamer.naam}",
        manufacturer="Zelfbouw",
        model=f"Kamer op groep {kamer.nr}",
        via_device=(DOMAIN, entry_id),
    )


class KamerEntiteit(Entity):
    """Een entiteit van één kamer, bijgewerkt door de regeling."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int, soort: str) -> None:
        self.regeling = regeling
        self.nr = nr
        self._attr_unique_id = f"{entry_id}_g{nr}_{soort}"
        self._attr_device_info = apparaat_kamer(entry_id, regeling.kamer(nr))

    @property
    def kamer(self) -> Kamer:
        return self.regeling.kamer(self.nr)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.regeling.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        self._ververs()
        self.async_write_ha_state()

    @callback
    def _ververs(self) -> None:
        """Zet de _attr_-waarden uit de kamer."""
        raise NotImplementedError
