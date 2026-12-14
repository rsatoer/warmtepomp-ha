"""Fase P1: een eigen pagina Warmtepomp in de zijbalk.

De pagina zelf staat in de map ``paneel`` (één JavaScript-bestand en het
lettertype van de controllerwebsite). Home Assistant serveert die map; de
pagina leest de toestanden uit ``hass`` en vraagt hier één keer op welke
entiteiten erbij horen (``warmtepomp/overzicht``). De instellingen lopen via
de gewone opties-flow (Configureren), dus dezelfde stappen en controles.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    BOILER_ENTITEITEN,
    DOMAIN,
    G_NAAM,
    G_REGELEN,
    G_SCHEMA,
    G_TEMP,
    G_VOCHT,
    GROEPEN,
    K_BEVESTIGEN,
    K_CONTROLLER_MELDING,
    K_GEMETEN,
    K_GEWENST,
    K_GROEPEN,
    K_MELDING_ACTIEF,
    K_ONDERHOUD_BEZIG,
    K_VERWARMEN,
    K_WOONKAMER_GROEP,
    STANDAARD_GROEPEN,
    STANDAARD_WOONKAMER_GROEP,
)
from .verwijzing import cfg_naar_ids

PANEEL_URL = "warmtepomp"
STATISCH_URL = "/warmtepomp_paneel"
ELEMENT = "warmtepomp-paneel"
MAP = Path(__file__).parent / "paneel"
_STATISCH = f"{DOMAIN}_paneel_statisch"
_PANEEL = f"{DOMAIN}_paneel"

# Met deze verwijzingen vindt de pagina het apparaat van de controller.
CONTROLLER_SLEUTELS = (K_GEMETEN, K_GEWENST, K_VERWARMEN, K_CONTROLLER_MELDING, K_MELDING_ACTIEF,
                       K_ONDERHOUD_BEZIG, K_BEVESTIGEN, *BOILER_ENTITEITEN)


def _lees_versie() -> str:
    return json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))["version"]


def _lees_vingerafdruk() -> str:
    """Verandert als de pagina verandert, zodat de browser niet de oude bewaart."""
    h = hashlib.sha1()
    for bestand in sorted(MAP.iterdir()):
        if bestand.is_file():
            h.update(bestand.read_bytes())
    return h.hexdigest()[:10]


async def async_paneel(hass: HomeAssistant) -> None:
    """De pagina in de zijbalk zetten (één keer zolang Home Assistant draait)."""
    if not hass.data.get(_STATISCH):
        hass.data[_STATISCH] = True
        await hass.http.async_register_static_paths([StaticPathConfig(STATISCH_URL, str(MAP), True)])
        websocket_api.async_register_command(hass, ws_overzicht)
    if hass.data.get(_PANEEL):
        return
    hass.data[_PANEEL] = True
    versie = await hass.async_add_executor_job(_lees_versie)
    vinger = await hass.async_add_executor_job(_lees_vingerafdruk)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEEL_URL,
        webcomponent_name=ELEMENT,
        sidebar_title="Warmtepomp",
        sidebar_icon="mdi:heat-pump",
        module_url=f"{STATISCH_URL}/warmtepomp-paneel.js?v={vinger}",
        embed_iframe=False,
        require_admin=False,
        config={"versie": versie},
    )


@callback
def async_paneel_weg(hass: HomeAssistant) -> None:
    """Bij verwijderen van de integratie: de pagina uit de zijbalk."""
    if hass.data.pop(_PANEEL, None):
        frontend.async_remove_panel(hass, PANEEL_URL)


def _controller(hass: HomeAssistant, cfg: dict[str, Any]) -> tuple[list[str], str | None, str | None]:
    """Alle entiteiten van het apparaat van de controller, en het adres van zijn website."""
    reg = er.async_get(hass)
    apparaat = None
    for sleutel in CONTROLLER_SLEUTELS:
        entity_id = cfg.get(sleutel)
        if not entity_id:
            continue
        item = reg.async_get(entity_id)
        if item is not None and item.device_id:
            apparaat = item.device_id
            break
    if apparaat is None:
        # Zonder apparaat: dan in elk geval de entiteiten uit de instellingen.
        return sorted({cfg[k] for k in CONTROLLER_SLEUTELS if cfg.get(k)}), None, None
    ids = sorted(e.entity_id for e in er.async_entries_for_device(reg, apparaat))
    url = naam = None
    toestel = dr.async_get(hass).async_get(apparaat)
    if toestel is not None:
        url = getattr(toestel, "configuration_url", None)
        naam = getattr(toestel, "name_by_user", None) or getattr(toestel, "name", None)
        if not url:
            for entry_id in getattr(toestel, "config_entries", ()) or ():
                ce = hass.config_entries.async_get_entry(entry_id)
                if ce is not None and ce.domain == "esphome" and ce.data.get("host"):
                    url = f"http://{ce.data['host']}"
                    break
    return ids, url, naam


def overzicht(hass: HomeAssistant, beheerder: bool) -> dict[str, Any]:
    """Wat de pagina nodig heeft om de toestanden te vinden."""
    entries = hass.config_entries.async_entries(DOMAIN)
    entry = next((e for e in entries if getattr(e, "runtime_data", None) is not None), None)
    if entry is None:
        return {"entry_id": None, "beheerder": beheerder}
    cfg = cfg_naar_ids(hass, {**entry.data, **entry.options})
    voor = f"{entry.entry_id}_"
    eigen = {
        e.unique_id[len(voor):]: e.entity_id
        for e in er.async_get(hass).entities.values()
        if e.platform == DOMAIN and str(e.unique_id).startswith(voor)
    }
    groepen = list(cfg.get(K_GROEPEN) or [])
    kamers = []
    for nr in range(1, GROEPEN + 1):
        g = groepen[nr - 1] if nr <= len(groepen) else {}
        kamers.append({
            "nr": nr,
            "naam": g.get(G_NAAM) or STANDAARD_GROEPEN[nr - 1][G_NAAM],
            "regelen": bool(g.get(G_REGELEN)),
            "temp": g.get(G_TEMP),
            "vocht": g.get(G_VOCHT),
            "schema": g.get(G_SCHEMA),
            "thermostaat": eigen.get(f"g{nr}_thermostaat"),
            "doel": eigen.get(f"g{nr}_doel"),
        })
    controller, url, naam = _controller(hass, cfg)
    return {
        "entry_id": entry.entry_id,
        "titel": entry.title,
        "beheerder": beheerder,
        "eigen": eigen,
        "kamers": kamers,
        "woonkamer_groep": int(cfg.get(K_WOONKAMER_GROEP) or STANDAARD_WOONKAMER_GROEP),
        "controller": controller,
        "controller_url": url,
        "controller_naam": naam,
    }


@websocket_api.websocket_command({vol.Required("type"): "warmtepomp/overzicht"})
@callback
def ws_overzicht(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_result(msg["id"], overzicht(hass, bool(connection.user and connection.user.is_admin)))
