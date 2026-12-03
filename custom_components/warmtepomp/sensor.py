"""Per kamer: het dauwpunt en het doel met de reden. Woonkamer: wat naar de UVR gaat.

Meldingen: de laatste melding, met wat er nog wacht op de speakers.
"""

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
from .entiteit import KamerEntiteit, apparaat_integratie
from .kamers import KamerRegeling
from .meldingen import Meldingen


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
    nieuw.append(NaarDeUVR(regeling, entry.entry_id))
    nieuw.append(LaatsteMelding(regeling.meldingen, entry.entry_id))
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


class NaarDeUVR(SensorEntity):
    """Wat de woonkamer naar de UVR stuurt (Regelen) of zou sturen (Meekijken).

    Bij Meekijken staat erbij wat de controller nu heeft (van de oude
    automatisering) en of dat gelijk is. Zo zie je vóór het overstappen of de
    integratie hetzelfde doet.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "naar_de_uvr"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:thermometer-auto"

    def __init__(self, regeling: KamerRegeling, entry_id: str) -> None:
        self.regeling = regeling
        self._attr_unique_id = f"{entry_id}_naar_de_uvr"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.regeling.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        self._ververs()
        self.async_write_ha_state()

    @callback
    def _ververs(self) -> None:
        r = self.regeling
        n = r.naar_uvr
        self._attr_native_value = n.gewenst
        gelijk = None
        if n.gewenst is not None and r.uvr_nu is not None:
            gelijk = abs(n.gewenst - r.uvr_nu) <= 0.05
        self._attr_extra_state_attributes = {
            "stand": r.stand_woonkamer,
            "reden": n.reden,
            "gemeten": n.gemeten,
            "verwarmen_toegestaan": n.verwarmen,
            "koelvraag": n.koelvraag,
            "nu_op_de_controller": r.uvr_nu,
            "gelijk": gelijk,
            "fout": r.sturen.fout,
        }


class LaatsteMelding(SensorEntity):
    """De laatste melding: titel als waarde, de rest als attributen.

    Met wachtend: wat de speakers nog moeten zeggen zodra er iemand is.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "laatste_melding"
    _attr_icon = "mdi:bell-outline"

    def __init__(self, meldingen: Meldingen, entry_id: str) -> None:
        self.meldingen = meldingen
        self._attr_unique_id = f"{entry_id}_laatste_melding"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.meldingen.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        self._ververs()
        self.async_write_ha_state()

    @callback
    def _ververs(self) -> None:
        m = self.meldingen
        laatste = m.laatste or {}
        titel = laatste.get("titel")
        self._attr_native_value = titel[:255] if titel else None
        plekken = m.speaker_slots()
        wachtend = [
            f"{w['titel']} ({', '.join(plekken[n][0] for n in w['speakers'] if n in plekken)})"
            for w in m.wachtrij
        ]
        self._attr_extra_state_attributes = {
            "tekst": laatste.get("tekst"),
            "soort": laatste.get("soort"),
            "niveau": laatste.get("niveau"),
            "tijd": laatste.get("tijd"),
            "verstuurd": laatste.get("verstuurd"),
            "wachtend": wachtend,
            "stille_uren_nu": m.stil_nu(),
            "stand": m.stand,
        }
