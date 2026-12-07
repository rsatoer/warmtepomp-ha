"""Het dashboard Kamers als YAML-bestand.

De integratie schrijft /config/warmtepomp_kamers.yaml en houdt het bij als je
kamers wijzigt. Met vijf regels in configuration.yaml wordt dat een dashboard
in de zijbalk (zie dashboard/Kamers.md). Het bestand wordt alleen
overschreven als de inhoud verandert.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    DASHBOARD_BESTAND,
    DOMAIN,
    G_TEMP,
    G_VOCHT,
    K_KAMERREGELING,
    K_KOELVRAAG,
    K_VAKANTIE,
    K_VERWARMEN,
    PRESET_GEEN,
    PRESET_VAKANTIE,
)

_LOGGER = logging.getLogger(__name__)

KOP = (
    "# Dashboard Kamers, gemaakt door de integratie Warmtepomp.\n"
    "# Dit bestand wordt overschreven als je kamers wijzigt: pas het hier niet aan.\n"
    "# Wil je een eigen versie, kopieer de inhoud dan naar een ander dashboard.\n"
)


def maak_dashboard(
    algemeen: list[str], kamers: list[dict[str, Any]], meldingen: list[str] | None = None,
    boiler: list[str] | None = None, boiler_temp: str | None = None,
) -> dict[str, Any]:
    """Bouw de dashboardconfiguratie.

    algemeen: entiteiten bovenaan (standen, naar de UVR, vakantie, controller).
    meldingen: stand, laatste melding en de knoppen test en bevestigen.
    boiler: de boilerkaart (optie), met boiler_temp voor een grafiek van 48 uur.
    kamers: per kamer naam, thermostaat, temp, vocht, dauwpunt, doel, comfort,
    laag en toeslag (een entity_id of None), en of het de woonkamer is.
    """
    kaarten: list[dict[str, Any]] = []
    if algemeen:
        kaarten.append({"type": "entities", "title": "Warmtepomp", "entities": algemeen})
    if meldingen:
        kaarten.append({"type": "entities", "title": "Meldingen", "entities": meldingen})
    if boiler:
        kaart: dict[str, Any] = {"type": "entities", "title": "Boiler", "entities": boiler}
        if boiler_temp:
            kaart = {"type": "vertical-stack", "cards": [kaart, {
                "type": "history-graph", "title": "Boiler (48 uur)", "hours_to_show": 48, "entities": [boiler_temp]}]}
        kaarten.append(kaart)
    for k in kamers:
        rijen = []
        for sleutel, naam in (
            ("temp", "Temperatuur"),
            ("vocht", "Luchtvochtigheid"),
            ("dauwpunt", "Dauwpunt"),
            ("doel", "Doel nu"),
            ("comfort", "Comfort"),
            ("laag", "Laag"),
            ("toeslag", "Toeslag als er iemand thuis is"),
        ):
            if k.get(sleutel):
                rijen.append({"entity": k[sleutel], "name": naam})
        stapel: list[dict[str, Any]] = []
        if k.get("thermostaat"):
            kaart_t: dict[str, Any] = {"type": "thermostat", "entity": k["thermostaat"], "name": k["naam"]}
            if k.get("woonkamer"):
                kaart_t["features"] = [
                    {"type": "climate-hvac-modes", "hvac_modes": ["auto", "heat", "cool", "off"]},
                    {"type": "climate-preset-modes", "style": "dropdown", "preset_modes": [PRESET_GEEN, PRESET_VAKANTIE]},
                ]
            else:
                kaart_t["features"] = [
                    {"type": "climate-hvac-modes", "hvac_modes": ["auto", "heat", "off"]},
                    {"type": "climate-preset-modes", "style": "dropdown", "preset_modes": [PRESET_GEEN, PRESET_VAKANTIE]},
                ]
            stapel.append(kaart_t)
        if rijen:
            kaart: dict[str, Any] = {"type": "entities", "entities": rijen}
            if not k.get("thermostaat"):
                kaart["title"] = k["naam"]
            stapel.append(kaart)
        if len(stapel) == 1:
            kaarten.append(stapel[0])
        elif stapel:
            kaarten.append({"type": "vertical-stack", "cards": stapel})
    temps: list[dict[str, str]] = []
    gezien: set[str] = set()
    for k in kamers:
        t = k.get("temp")
        if t and t not in gezien:
            gezien.add(t)
            temps.append({"entity": t, "name": k["naam"]})
    if temps:
        kaarten.append(
            {
                "type": "history-graph",
                "title": "Temperatuur per kamer (48 uur)",
                "hours_to_show": 48,
                "entities": temps,
            }
        )
    return {
        "title": "Kamers",
        "views": [
            {"title": "Kamers", "path": "kamers", "icon": "mdi:home-thermometer", "cards": kaarten}
        ],
    }


def naar_yaml(config: dict[str, Any]) -> str:
    return KOP + yaml.safe_dump(config, allow_unicode=True, sort_keys=False, width=120)


def _entiteiten(hass: HomeAssistant, entry: ConfigEntry) -> tuple[list[str], list[dict[str, Any]], list[str]]:  # noqa: C901
    reg = er.async_get(hass)
    regeling = entry.runtime_data
    eid = entry.entry_id

    def zoek(platform: str, uid: str) -> str | None:
        return reg.async_get_entity_id(platform, DOMAIN, uid)

    algemeen = [
        e
        for e in (
            zoek("select", f"{eid}_stand_kamers"),
            zoek("select", f"{eid}_stand_woonkamer"),
            zoek("sensor", f"{eid}_naar_de_uvr"),
            regeling.eid(regeling.cfg.get(K_KAMERREGELING)),
            regeling.eid(regeling.cfg.get(K_VAKANTIE)),
            zoek("number", f"{eid}_vakantie_temp"),
            regeling.eid(regeling.cfg.get(K_VERWARMEN)),
            regeling.eid(regeling.cfg.get(K_KOELVRAAG)),
        )
        if e
    ]
    meldingen = [
        e
        for e in (
            zoek("select", f"{eid}_stand_meldingen"),
            zoek("sensor", f"{eid}_laatste_melding"),
            zoek("button", f"{eid}_testmelding"),
            zoek("button", f"{eid}_bevestigen"),
        )
        if e
    ]
    kamers = []
    for k in regeling.kamers:
        rij = {
            "naam": k.naam,
            "thermostaat": zoek("climate", f"{eid}_g{k.nr}_thermostaat"),
            "temp": regeling.eid(k.cfg.get(G_TEMP)),
            "vocht": regeling.eid(k.cfg.get(G_VOCHT)),
            "dauwpunt": zoek("sensor", f"{eid}_g{k.nr}_dauwpunt"),
            "doel": zoek("sensor", f"{eid}_g{k.nr}_doel"),
            "comfort": zoek("number", f"{eid}_g{k.nr}_comfort"),
            "laag": zoek("number", f"{eid}_g{k.nr}_laag"),
            "toeslag": zoek("number", f"{eid}_g{k.nr}_toeslag"),
            "woonkamer": k.nr == regeling.woonkamer_groep,
        }
        if rij["thermostaat"] or rij["temp"]:
            kamers.append(rij)
    # De woonkamer (de huisthermostaat) bovenaan
    kamers.sort(key=lambda r: 0 if r["woonkamer"] else 1)
    return algemeen, kamers, meldingen


def _schrijf(pad: Path, tekst: str) -> bool:
    try:
        if pad.exists() and pad.read_text(encoding="utf-8") == tekst:
            return False
    except OSError:
        pass
    pad.write_text(tekst, encoding="utf-8")
    return True


async def async_schrijf_dashboard(hass: HomeAssistant, entry: ConfigEntry) -> None:
    algemeen, kamers, meldingen = _entiteiten(hass, entry)
    boiler, boiler_temp = _boiler(hass, entry)
    tekst = naar_yaml(maak_dashboard(algemeen, kamers, meldingen, boiler, boiler_temp))
    pad = Path(hass.config.path(DASHBOARD_BESTAND))
    try:
        gewijzigd = await hass.async_add_executor_job(_schrijf, pad, tekst)
    except OSError as err:
        _LOGGER.warning("Dashboardbestand %s schrijven lukt niet: %s", pad, err)
        return
    if gewijzigd:
        _LOGGER.info("Dashboardbestand %s bijgewerkt", pad)


def _boiler(hass: HomeAssistant, entry: ConfigEntry) -> tuple[list[str], str | None]:
    """De boilerkaart, alleen met de optie aan."""
    from .const import K_B_LAADVERMOGEN, K_B_S6, K_OPT_KAART  # noqa: PLC0415

    regeling = entry.runtime_data
    if not regeling.cfg.get(K_OPT_KAART):
        return [], None
    reg = er.async_get(hass)
    eid = entry.entry_id

    def zoek(platform: str, uid: str) -> str | None:
        return reg.async_get_entity_id(platform, DOMAIN, uid)

    temp = regeling.eid(regeling.cfg.get(K_B_S6))
    lijst = [e for e in (
        zoek("select", f"{eid}_stand_boiler"),
        temp,
        zoek("sensor", f"{eid}_boiler_plan"),
        regeling.eid(regeling.cfg.get(K_B_LAADVERMOGEN)),
        zoek("sensor", f"{eid}_boiler_leerpunten"),
        zoek("sensor", f"{eid}_boiler_laadlogboek"),
        zoek("button", f"{eid}_leerpunten_wissen"),
    ) if e]
    return lijst, temp
