"""Warmtepomp: één integratie voor de warmtepomp en de controller.

Fase I1: regelen per kamer. Een thermostaat per kamer met weekschema,
toeslag en vakantie; de kamers gaan elke minuut naar de controller.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later

from .dashboard import async_schrijf_dashboard
from .kamers import KamerRegeling

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.SENSOR, Platform.SELECT]

type WarmtepompConfigEntry = ConfigEntry[KamerRegeling]


def instellingen(entry: ConfigEntry) -> dict[str, Any]:
    """De instellingen: eerst uit de wizard, daarna wat via Configureren is gewijzigd."""
    return {**entry.data, **entry.options}


async def async_setup_entry(hass: HomeAssistant, entry: WarmtepompConfigEntry) -> bool:
    regeling = KamerRegeling(hass, entry.entry_id, instellingen(entry))
    entry.runtime_data = regeling
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await regeling.async_start()
    entry.async_on_unload(regeling.async_stop)

    async def _dashboard(_nu: Any) -> None:
        await async_schrijf_dashboard(hass, entry)

    # Even wachten tot alle entiteiten hun naam in het register hebben.
    entry.async_on_unload(async_call_later(hass, 10, _dashboard))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WarmtepompConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Bij verwijderen de waarschuwingen opruimen."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from .const import DOMAIN  # noqa: PLC0415
    from .kamers import ISSUE_NIET_GEVONDEN, ISSUE_OP_WOONKAMER, ISSUE_REGELT_AL  # noqa: PLC0415

    for issue_id in (ISSUE_NIET_GEVONDEN, ISSUE_OP_WOONKAMER, ISSUE_REGELT_AL):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
