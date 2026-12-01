"""Een thermostaat per kamer.

Automatisch: het weekschema (comfort of laag), met toeslag als er iemand thuis
is en de vakantietemperatuur als de schakelaar Vakantie aan staat.
Draai je aan de thermostaat, dan gaat hij naar Handmatig met die temperatuur,
tot je zelf weer Automatisch kiest. Uit: de klep mag dicht, de controller
bewaakt de bodemtemperatuur en het vocht.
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
from .const import MODUS_AUTO, MODUS_HANDMATIG, MODUS_UIT, TEMP_MAX, TEMP_MIN
from .entiteit import KamerEntiteit
from .kamers import KamerRegeling

MODUS_NAAR_HVAC = {
    MODUS_AUTO: HVACMode.AUTO,
    MODUS_HANDMATIG: HVACMode.HEAT,
    MODUS_UIT: HVACMode.OFF,
}
HVAC_NAAR_MODUS = {v: k for k, v in MODUS_NAAR_HVAC.items()}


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
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = TEMP_MIN
    _attr_max_temp = TEMP_MAX
    _attr_target_temperature_step = 0.5
    _attr_precision = 0.1

    def __init__(self, regeling: KamerRegeling, entry_id: str, nr: int) -> None:
        super().__init__(regeling, entry_id, nr, "thermostaat")
        self._ververs()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        vorige = await self.async_get_last_state()
        if vorige is not None:
            modus = {h.value: m for h, m in HVAC_NAAR_MODUS.items()}.get(vorige.state)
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
        self._attr_hvac_mode = MODUS_NAAR_HVAC.get(k.modus, HVACMode.AUTO)
        self._attr_native_current_temperature = k.temp
        self._attr_current_humidity = k.vocht
        self._attr_native_target_temperature = k.doel if k.modus != MODUS_UIT else None
        self._attr_extra_state_attributes = {
            "groep": k.nr,
            "reden": k.reden,
            "dauwpunt": k.dauwpunt,
            "handmatig": k.handmatig,
            "naar_controller": {0: "geen regeling", 1: "regelen", 2: "uit"}.get(k.stand),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temp = kwargs.get(ATTR_TEMPERATURE)
        modus = kwargs.get("hvac_mode")
        if modus is not None and HVACMode(modus) == HVACMode.OFF:
            await self.async_set_hvac_mode(HVACMode.OFF)
            return
        if temp is None:
            return
        self.regeling.zet_modus(self.nr, MODUS_HANDMATIG, float(temp))
        self.regeling.bereken()
        self._ververs()
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        modus = HVAC_NAAR_MODUS[HVACMode(hvac_mode)]
        k = self.kamer
        handmatig = k.handmatig
        if modus == MODUS_HANDMATIG and handmatig is None:
            # Handmatig zonder eerdere temperatuur: begin bij wat nu gevraagd wordt.
            handmatig = k.doel if k.doel is not None else float(k.cfg.get("comfort") or 20.0)
        self.regeling.zet_modus(self.nr, modus, handmatig)
        self.regeling.bereken()
        self._ververs()
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
