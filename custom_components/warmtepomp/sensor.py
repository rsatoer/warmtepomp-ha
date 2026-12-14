"""Per kamer: het dauwpunt en het doel met de reden. Woonkamer: wat naar de UVR gaat.

Meldingen: de laatste melding, met wat er nog wacht op de speakers.
Woonkamer en boiler: wie regelt nu echt (Home Assistant, controller, warmtepomp).
"""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import WarmtepompConfigEntry
from .entiteit import KamerEntiteit, apparaat_integratie
from .kamers import KamerRegeling
from .boiler import BoilerPlan
from .const import K_OPT_LOGBOEK, WIE_BOILER, WIE_WOONKAMER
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
    nieuw.append(WoonkamerWieRegelt(regeling, entry.entry_id))
    nieuw.append(BoilerWieRegelt(regeling.boiler, entry.entry_id))
    nieuw.append(LaatsteMelding(regeling.meldingen, entry.entry_id))
    nieuw.append(BoilerPlanSensor(regeling.boiler, entry.entry_id))
    nieuw.append(BoilerLeerpunten(regeling.boiler, entry.entry_id))
    if regeling.cfg.get(K_OPT_LOGBOEK):
        nieuw.append(BoilerLaadlogboek(regeling.boiler, entry.entry_id))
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


class _BoilerSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, boiler: BoilerPlan, entry_id: str, soort: str) -> None:
        self.boiler = boiler
        self._attr_unique_id = f"{entry_id}_{soort}"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.boiler.luister(self._bijwerken))

    @callback
    def _bijwerken(self) -> None:
        self._ververs()
        self.async_write_ha_state()

    @callback
    def _ververs(self) -> None:
        raise NotImplementedError


class BoilerPlanSensor(_BoilerSensor):
    """Het plan voor vannacht en de startgrens van het zonneladen; met gelijk (Meekijken)."""

    _attr_translation_key = "boiler_plan"
    _attr_icon = "mdi:water-boiler-auto"

    def __init__(self, boiler: BoilerPlan, entry_id: str) -> None:
        super().__init__(boiler, entry_id, "boiler_plan")

    @callback
    def _ververs(self) -> None:
        b = self.boiler
        plan = b.plan or {}
        self._attr_native_value = plan.get("kort")
        self._attr_extra_state_attributes = {
            "tekst": plan.get("tekst"),
            "zonneladen": plan.get("zon_tekst"),
            "grens": plan.get("grens"),
            "nacht_van": plan.get("nacht_van"),
            "nacht_tot": plan.get("nacht_tot"),
            "start": plan.get("start"),
            "eind": plan.get("eind"),
            "startgrens_zon": plan.get("startgrens_zon"),
            "laadduur": plan.get("laadduur"),
            "doel": plan.get("doel"),
            "bewaking": plan.get("bewaking"),
            "minuten_per_graad": b.min_per_graad(),
            "genoeg_zon_vanaf": b.zon_drempel,
            "gemaakt": plan.get("gemaakt"),
            "overdag_laden_om": b.overdag_om,
            "weekend": b.weekend_tekst or None,
            "stand": b.stand,
            "nu_op_de_controller": b.nu_op_de_controller(),
            "gelijk": b.gelijk(),
        }


class BoilerLeerpunten(_BoilerSensor):
    """Hoeveel leerpunten de laatste 30 dagen, met de laatste tien en wat hij geleerd heeft."""

    _attr_translation_key = "boiler_leerpunten"
    _attr_icon = "mdi:school-outline"

    def __init__(self, boiler: BoilerPlan, entry_id: str) -> None:
        super().__init__(boiler, entry_id, "boiler_leerpunten")

    @callback
    def _ververs(self) -> None:
        b = self.boiler
        self._attr_native_value = len(b.leerpunten)
        self._attr_extra_state_attributes = {
            "laatste": [f"{lp['tijd'][:16].replace('T', ' ')} {lp['tekst']}" for lp in b.leerpunten[-10:]],
            "zon_factor": b.zon_factor,
            "genoeg_zon_vanaf": b.zon_drempel,
            "minuten_per_graad": b.min_per_graad(),
            "bewaking_actief": b.bewaking(),
        }


class BoilerLaadlogboek(_BoilerSensor):
    """Optie: de laatste 20 laadbeurten (wanneer, hoe lang, waarom, hoe warm)."""

    _attr_translation_key = "boiler_laadlogboek"
    _attr_icon = "mdi:format-list-bulleted"

    def __init__(self, boiler: BoilerPlan, entry_id: str) -> None:
        super().__init__(boiler, entry_id, "boiler_laadlogboek")

    @callback
    def _ververs(self) -> None:
        beurten = self.boiler.laadbeurten
        laatste = beurten[-1] if beurten else None
        self._attr_native_value = (
            f"{laatste['start'][:16].replace('T', ' ')}, {laatste['minuten']} min" if laatste else None
        )
        self._attr_extra_state_attributes = {"laadbeurten": list(reversed(beurten))}


class _WieRegelt(SensorEntity):
    """Wie regelt nu echt; volgt de stand én de entiteiten van de controller."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, bron, entry_id: str, soort: str) -> None:
        self.bron = bron
        self._attr_unique_id = f"{entry_id}_{soort}"
        self._attr_device_info = apparaat_integratie(entry_id)
        self._ververs()

    def _gevolgd(self) -> list[str]:
        raise NotImplementedError

    def _stand(self) -> str:
        raise NotImplementedError

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.bron.luister(self._bijwerken))
        ids = self._gevolgd()
        if ids:
            self.async_on_remove(async_track_state_change_event(self.hass, ids, self._gewijzigd))

    @callback
    def _gewijzigd(self, _event: Event) -> None:
        self._bijwerken()

    @callback
    def _bijwerken(self) -> None:
        oud = (self._attr_native_value, dict(self._attr_extra_state_attributes or {}))
        self._ververs()
        if (self._attr_native_value, self._attr_extra_state_attributes) != oud:
            self.async_write_ha_state()

    @callback
    def _ververs(self) -> None:
        wie, uitleg = self.bron.wie_regelt()
        self._attr_native_value = wie
        self._attr_extra_state_attributes = {"uitleg": uitleg, "stand": self._stand()}


class WoonkamerWieRegelt(_WieRegelt):
    """Woonkamer: Home Assistant regelt, of de warmtepomp regelt (RAS)."""

    _attr_translation_key = "woonkamer_wie_regelt"
    _attr_options = WIE_WOONKAMER
    _attr_icon = "mdi:home-thermometer"

    def __init__(self, regeling: KamerRegeling, entry_id: str) -> None:
        super().__init__(regeling, entry_id, "woonkamer_wie_regelt")

    def _gevolgd(self) -> list[str]:
        ids = self.bron.controller_ids()
        return [e for e in (ids["gewenst"], ids["gemeten"], ids["verwarmen"]) if e]

    def _stand(self) -> str:
        return self.bron.stand_woonkamer


class BoilerWieRegelt(_WieRegelt):
    """Boiler: Home Assistant regelt, de controller regelt, of de warmtepomp regelt (tijdprogramma)."""

    _attr_translation_key = "boiler_wie_regelt"
    _attr_options = WIE_BOILER
    _attr_icon = "mdi:water-boiler-auto"

    def __init__(self, boiler: BoilerPlan, entry_id: str) -> None:
        super().__init__(boiler, entry_id, "boiler_wie_regelt")

    def _gevolgd(self) -> list[str]:
        return self.bron.gevolgd_voor_wie()

    def _stand(self) -> str:
        return self.bron.stand
