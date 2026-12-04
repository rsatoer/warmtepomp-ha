"""Warmtepomp: één integratie voor de warmtepomp en de controller.

Fase I1: regelen per kamer. Een thermostaat per kamer met weekschema,
toeslag en vakantie; de kamers gaan elke minuut naar de controller.
Fase I2: de woonkamer naar de UVR. Fase I3a: meldingen.
"""

from __future__ import annotations

from collections.abc import Callable
import copy
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later

from .dashboard import async_schrijf_dashboard
from .kamers import KamerRegeling
from .meldingen import Meldingen
from .const import (
    K_GEMETEN,
    K_GEWENST,
    K_KOELVRAAG,
    K_MELDING,
    K_STAND_MELDINGEN,
    K_STAND_WOONKAMER,
    K_VERWARMEN,
    K_WOONKAMER_GROEP,
    STAND_MEEKIJKEN,
)
from .verwijzing import cfg_naar_vast

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.SENSOR, Platform.SELECT, Platform.NUMBER, Platform.BUTTON]

type WarmtepompConfigEntry = ConfigEntry[KamerRegeling]


def instellingen(entry: ConfigEntry) -> dict[str, Any]:
    """De instellingen: eerst uit de wizard, daarna wat via Configureren is gewijzigd."""
    return {**entry.data, **entry.options}


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """0.1.0 bewaarde entity-ID's; vanaf 0.1.1 de vaste nummers uit het register."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        hass.config_entries.async_update_entry(
            entry,
            data=cfg_naar_vast(hass, dict(entry.data)),
            options=cfg_naar_vast(hass, dict(entry.options)) if entry.options else entry.options,
            minor_version=2,
        )
        _LOGGER.info("Warmtepomp: verwijzingen omgezet naar vaste nummers")
    if entry.minor_version < 3:
        # I2: de entiteiten van de controller voor de woonkamer erbij zoeken.
        from .config_flow import voorstel_controller  # noqa: PLC0415

        gevonden = voorstel_controller(hass)
        extra = {k: gevonden[k] for k in (K_GEMETEN, K_GEWENST, K_VERWARMEN, K_KOELVRAAG, K_WOONKAMER_GROEP)}
        extra[K_STAND_WOONKAMER] = STAND_MEEKIJKEN
        extra = cfg_naar_vast(hass, extra)
        data = {**entry.data, **extra}
        options = {**entry.options, **extra} if entry.options else entry.options
        hass.config_entries.async_update_entry(entry, data=data, options=options, minor_version=3)
        _LOGGER.info("Warmtepomp: woonkamer toegevoegd (stand Meekijken)")
    if entry.minor_version < 4:
        # I3a: meldingen. De entiteiten van de controller zoeken; de telefoon blijft.
        from .config_flow import (  # noqa: PLC0415
            voorstel_controller_meldingen,
            voorstel_meldingen,
            voorstel_speakers,
            voorstel_telefoon,
        )

        extra = {
            **voorstel_controller_meldingen(hass), **voorstel_meldingen(hass),
            **voorstel_telefoon(hass), **voorstel_speakers(hass),
        }
        if {**entry.data, **entry.options}.get(K_MELDING):
            extra.pop(K_MELDING, None)
        extra[K_STAND_MELDINGEN] = STAND_MEEKIJKEN
        extra = cfg_naar_vast(hass, extra)
        data = {**entry.data, **extra}
        options = {**entry.options, **extra} if entry.options else entry.options
        hass.config_entries.async_update_entry(entry, data=data, options=options, minor_version=4)
        _LOGGER.info("Warmtepomp: meldingen toegevoegd (stand Meekijken)")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WarmtepompConfigEntry) -> bool:
    regeling = KamerRegeling(hass, entry.entry_id, instellingen(entry))
    entry.runtime_data = regeling

    @callback
    def _bewaar(cfg: dict[str, Any]) -> None:
        """Instelling vanaf het dashboard: in de opties bewaren, zonder herladen."""
        hass.config_entries.async_update_entry(entry, options=copy.deepcopy(cfg))

    regeling.bewaar = _bewaar
    meldingen = Meldingen(hass, regeling)
    regeling.meldingen = meldingen
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await regeling.async_start()
    entry.async_on_unload(regeling.async_stop)
    await meldingen.async_start()
    entry.async_on_unload(meldingen.async_stop)

    gepland: list[Callable[[], None]] = []

    async def _dashboard(_nu: Any) -> None:
        gepland.clear()
        await async_schrijf_dashboard(hass, entry)

    @callback
    def _dashboard_later(seconden: float) -> None:
        if not gepland:
            gepland.append(async_call_later(hass, seconden, _dashboard))

    @callback
    def _register_gewijzigd(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """Een entiteit is hernoemd, gemaakt of verwijderd."""
        data = event.data
        if data["action"] == "update" and "old_entity_id" not in data:
            return
        regeling.herabonneer()
        meldingen.herabonneer()
        _dashboard_later(5)

    @callback
    def _stop_gepland() -> None:
        for weg in gepland:
            weg()
        gepland.clear()

    entry.async_on_unload(hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, _register_gewijzigd))
    entry.async_on_unload(_stop_gepland)
    # Even wachten tot alle entiteiten hun naam in het register hebben.
    _dashboard_later(10)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WarmtepompConfigEntry) -> bool:
    meldingen = getattr(entry.runtime_data, "meldingen", None)
    if meldingen is not None:
        await meldingen.async_bewaar_nu()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Bij verwijderen de waarschuwingen opruimen."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from .const import DOMAIN  # noqa: PLC0415
    from .kamers import ALLE_ISSUES  # noqa: PLC0415
    from .meldingen import ALLE_ISSUES as MELDING_ISSUES  # noqa: PLC0415

    for issue_id in (*ALLE_ISSUES, *MELDING_ISSUES):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
