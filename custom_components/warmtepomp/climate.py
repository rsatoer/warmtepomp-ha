"""Een thermostaat per kamer.

Automatisch: het weekschema (comfort of laag), met toeslag als er iemand thuis
is en de vakantietemperatuur als de schakelaar Vakantie aan staat.
Draai je aan de thermostaat, dan gaat hij naar Handmatig met die temperatuur,
tot je zelf weer Automatisch kiest. Uit: de klep mag dicht, de controller
bewaakt de bodemtemperatuur en het vocht.

Vakantie hoort bij de mensen, niet bij een kamer: de voorinstelling Vakantie
op één thermostaat zet het hele huis op vakantie (de schakelaar Vakantie van
de controller). Draaien op vakantie verschuift de vakantietemperatuur. Kies je
op vakantie bij één thermostaat Geen of een stand, dan is iedereen terug: de
vakantie gaat uit en elke kamer staat weer zoals vóór de vakantie.

De woonkamer (fase I2) is de huisthermostaat: hij heeft ook Koelen
(koelvraag aan, verwarmen uit).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import WarmtepompConfigEntry
from .const import (
    K_VAKANTIE_TEMP,
    MODUS_AUTO,
    MODUS_HANDMATIG,
    MODUS_KOELEN,
    MODUS_UIT,
    PRESET_GEEN,
    PRESET_VAKANTIE,
    TEMP_MAX,
    TEMP_MIN,
)
from .entiteit import KamerEntiteit
from .kamers import KamerRegeling

MODUS_NAAR_HVAC = {
    MODUS_AUTO: HVACMode.AUTO,
    MODUS_HANDMATIG: HVACMode.HEAT,
    MODUS_KOELEN: HVACMode.COOL,
    MODUS_UIT: HVACMode.OFF,
}
HVAC_NAAR_MODUS = {v: k for k, v in MODUS_NAAR_HVAC.items()}

BASIS = (
    ClimateEntityFeature.TARGET_TEMPERATURE
    | ClimateEntityFeature.TURN_ON
    | ClimateEntityFeature.TURN_OFF
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WarmtepompConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    regeling = entry.runtime_data
    async_add_entities(
        KamerThermostaat(regeling, entry.entry_id, k.nr) for k in regeling.kamers if k.regelt
    )


class KamerThermostaat(KamerEntiteit, RestoreEntity, ClimateEntity):
    """De thermostaat van één kamer."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = TEMP_MIN
    _attr_max_temp = TEMP_MAX
    _attr_target_temperature_step = 0.5
    _attr_precision = 0.1

    _attr_translation_key = "kamer"
    _attr_supported_features = BASIS | ClimateEntityFeature.PRESET_MODE
    _attr_preset_modes = [PRESET_GEEN, PRESET_VAKANTIE]

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int) -> None:
        super().__init__(regeling, entry_id, nr, "thermostaat")
        self.is_woonkamer = nr == regeling.woonkamer_groep
        if self.is_woonkamer:
            self._attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL, HVACMode.OFF]
        else:
            self._attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        vorige = await self.async_get_last_state()
        if vorige is not None:
            modus = {h.value: m for h, m in HVAC_NAAR_MODUS.items()}.get(vorige.state)
            if modus == MODUS_KOELEN and not self.is_woonkamer:
                modus = MODUS_AUTO
            handmatig = vorige.attributes.get("handmatig")
            k = self.kamer
            if modus is not None:
                k.modus = modus
            if isinstance(handmatig, (int, float)):
                k.handmatig = float(handmatig)
            self._ververs()
            self.regeling.wijziging()

    @callback
    def _ververs(self) -> None:
        k = self.kamer
        r = self.regeling
        self._attr_hvac_mode = MODUS_NAAR_HVAC.get(k.modus, HVACMode.AUTO)
        self._attr_native_current_temperature = k.temp
        self._attr_current_humidity = k.vocht
        self._attr_native_target_temperature = k.doel if k.modus != MODUS_UIT else None
        self._attr_preset_mode = PRESET_VAKANTIE if r.vakantie else PRESET_GEEN
        attrs: dict[str, Any] = {
            "groep": k.nr,
            "reden": k.reden,
            "dauwpunt": k.dauwpunt,
            "handmatig": k.handmatig,
            "naar_controller": {0: "geen regeling", 1: "regelen", 2: "uit"}.get(k.stand),
        }
        if self.is_woonkamer:
            attrs["naar_de_uvr"] = r.naar_uvr.gewenst
            attrs["stand_woonkamer"] = r.stand_woonkamer
        self._attr_extra_state_attributes = attrs

    @callback
    def _schrijf(self) -> None:
        self.regeling.bereken()
        self._ververs()
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temp = kwargs.get(ATTR_TEMPERATURE)
        modus = kwargs.get("hvac_mode")
        if modus is not None:
            await self.async_set_hvac_mode(HVACMode(modus))
        if temp is None:
            return
        if self.regeling.vakantie:
            # Op vakantie verschuift de knop de vakantietemperatuur (voor het hele huis).
            self.regeling.zet_instelling(None, K_VAKANTIE_TEMP, float(temp))
        else:
            self.regeling.zet_modus(self.nr, MODUS_HANDMATIG, float(temp))
        self._schrijf()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        modus = HVAC_NAAR_MODUS[HVACMode(hvac_mode)]
        if modus == MODUS_KOELEN and not self.is_woonkamer:
            return
        if self.regeling.vakantie:
            # Een stand kiezen op vakantie: iedereen is terug, de vakantie gaat uit.
            await self.regeling.async_zet_vakantie(False)
        k = self.kamer
        handmatig = k.handmatig
        if modus == MODUS_HANDMATIG and handmatig is None:
            # Handmatig zonder eerdere temperatuur: begin bij wat nu gevraagd wordt.
            handmatig = k.doel if k.doel is not None else float(k.cfg.get("comfort") or 20.0)
        self.regeling.zet_modus(self.nr, modus, handmatig)
        self._schrijf()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self.regeling.async_zet_vakantie(preset_mode == PRESET_VAKANTIE)

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
