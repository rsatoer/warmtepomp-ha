"""Warmtepomp: één integratie voor de warmtepomp en de controller.

Fase I1: regelen per kamer. Een thermostaat per kamer met weekschema,
toeslag en vakantie; de kamers gaan elke minuut naar de controller.
Fase I2: de woonkamer naar de UVR. Fase I3a: meldingen. Fase I3b: boiler en energie.
Fase P1: een eigen pagina Warmtepomp in de zijbalk (paneel.py).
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
from .boiler import BoilerPlan
from .meldingen import Meldingen
from .paneel import async_paneel, async_paneel_weg
from .const import (
    K_GEMETEN,
    K_GEWENST,
    K_KOELVRAAG,
    K_MELDING,
    K_MELDING_2,
    K_NIET_NAAR,
    K_PERSOON_1,
    K_PERSOON_2,
    K_SOORTEN,
    K_STAND_BOILER,
    K_STAND_MELDINGEN,
    K_TELEFOON_SOORTEN,
    SOORT_BOILER,
    SOORT_BOILERPLAN,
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
            # Er was al een telefoon gekozen: die blijft (de overstap naar personen volgt bij 0.6.0).
            extra.pop(K_MELDING, None)
            extra.pop(K_PERSOON_1, None)
        extra[K_STAND_MELDINGEN] = STAND_MEEKIJKEN
        extra = cfg_naar_vast(hass, extra)
        data = {**entry.data, **extra}
        options = {**entry.options, **extra} if entry.options else entry.options
        hass.config_entries.async_update_entry(entry, data=data, options=options, minor_version=4)
        _LOGGER.info("Warmtepomp: meldingen toegevoegd (stand Meekijken)")
    if entry.minor_version < 5:
        # I3b: boiler en energiecontract. Voorstellen uit de oude helpers; Meekijken.
        from .config_flow import voorstel_boiler, voorstel_boiler_controller, voorstel_energie  # noqa: PLC0415

        huidig = {**entry.data, **entry.options}
        extra = {**voorstel_energie(hass), **voorstel_boiler(hass), **voorstel_boiler_controller(hass)}
        extra[K_STAND_BOILER] = STAND_MEEKIJKEN
        for sleutel in (K_SOORTEN, K_TELEFOON_SOORTEN):
            lijst = huidig.get(sleutel)
            if lijst is not None:
                extra[sleutel] = list(lijst) + [s for s in (SOORT_BOILER, SOORT_BOILERPLAN) if s not in lijst]
        extra = cfg_naar_vast(hass, extra)
        data = {**entry.data, **extra}
        options = {**entry.options, **extra} if entry.options else entry.options
        hass.config_entries.async_update_entry(entry, data=data, options=options, minor_version=5)
        _LOGGER.info("Warmtepomp: boiler toegevoegd (stand Meekijken)")
    if entry.minor_version < 6:
        # 0.6.0: meldingen naar personen. De persoon bij de gekozen telefoon wordt
        # Persoon 1 of 2; vindt hij die niet, dan blijft de telefoon gewoon werken.
        from .meldingen import persoon_van_dienst  # noqa: PLC0415

        huidig = {**entry.data, **entry.options}
        extra: dict[str, Any] = {K_NIET_NAAR: list(huidig.get(K_NIET_NAAR) or [])}
        for persoon_k, telefoon_k in ((K_PERSOON_1, K_MELDING), (K_PERSOON_2, K_MELDING_2)):
            if huidig.get(persoon_k):
                continue
            persoon = persoon_van_dienst(hass, huidig.get(telefoon_k))
            if persoon:
                extra[persoon_k] = persoon
                extra[telefoon_k] = None
                _LOGGER.info("Warmtepomp: meldingen van %s gaan nu naar %s", huidig.get(telefoon_k), persoon)
        extra = cfg_naar_vast(hass, extra)
        data = {**entry.data, **extra}
        options = {**entry.options, **extra} if entry.options else entry.options
        hass.config_entries.async_update_entry(entry, data=data, options=options, minor_version=6)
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
    boiler = BoilerPlan(hass, regeling)
    boiler.meldingen = meldingen
    regeling.boiler = boiler
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await regeling.async_start()
    entry.async_on_unload(regeling.async_stop)
    await meldingen.async_start()
    entry.async_on_unload(meldingen.async_stop)
    await boiler.async_start()
    entry.async_on_unload(boiler.async_stop)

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
        boiler.herabonneer()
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
    try:
        await async_paneel(hass)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Warmtepomp: de pagina in de zijbalk lukt niet; de rest werkt gewoon")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WarmtepompConfigEntry) -> bool:
    for deel in ("meldingen", "boiler"):
        onderdeel = getattr(entry.runtime_data, deel, None)
        if onderdeel is not None:
            await onderdeel.async_bewaar_nu()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Bij verwijderen de waarschuwingen opruimen."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from .const import DOMAIN  # noqa: PLC0415
    from .kamers import ALLE_ISSUES  # noqa: PLC0415
    from .boiler import ALLE_ISSUES as BOILER_ISSUES  # noqa: PLC0415
    from .meldingen import ALLE_ISSUES as MELDING_ISSUES  # noqa: PLC0415

    for issue_id in (*ALLE_ISSUES, *MELDING_ISSUES, *BOILER_ISSUES):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    async_paneel_weg(hass)
