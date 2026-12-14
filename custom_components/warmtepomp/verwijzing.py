"""Verwijzingen naar andere entiteiten, bestand tegen hernoemen.

Home Assistant 2026 zet de ruimte en het apparaat in de entity-ID. Geef je een
sensor een andere naam of ruimte, dan kan zijn ID veranderen. Daarom bewaart de
integratie het vaste interne nummer uit het entiteitenregister (een UUID) en
zoekt hij steeds de huidige ID op. Staat een entiteit niet in het register
(bijvoorbeeld uit YAML zonder unique_id), dan blijft de ID zelf bewaard.
"""

from __future__ import annotations

import copy
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    G_SCHEMA,
    G_TEMP,
    G_VOCHT,
    K_BEVESTIGEN,
    K_BEWEGINGEN,
    K_CONTROLLER_MELDING,
    K_GEMETEN,
    K_GEWENST,
    K_GROEPEN,
    K_KAMERREGELING,
    K_KOELVRAAG,
    K_MELDING_ACTIEF,
    K_ONDERHOUD_BEZIG,
    K_PERSONEN,
    K_PERSOON_1,
    K_PERSOON_2,
    K_TTS,
    K_VAKANTIE,
    K_VERWARMEN,
    K_ZON_MORGEN,
    K_ZON_VANDAAG,
    BOILER_ENTITEITEN,
    SPEAKERS,
    k_speaker,
    k_speaker_beweging,
)

ENKEL = (
    K_KAMERREGELING, K_VAKANTIE, K_GEMETEN, K_GEWENST, K_VERWARMEN, K_KOELVRAAG,
    K_CONTROLLER_MELDING, K_MELDING_ACTIEF, K_ONDERHOUD_BEZIG, K_BEVESTIGEN, K_TTS, K_PERSOON_1, K_PERSOON_2,
    *(k_speaker(n) for n in range(1, SPEAKERS + 1)),
    *(k_speaker_beweging(n) for n in range(1, SPEAKERS + 1)),
    *BOILER_ENTITEITEN, K_ZON_VANDAAG, K_ZON_MORGEN,
)
LIJST = (K_PERSONEN, K_BEWEGINGEN)
PER_GROEP = (G_TEMP, G_VOCHT, G_SCHEMA)


def naar_vast(hass: HomeAssistant, waarde: str | None) -> str | None:
    """entity-ID naar het vaste nummer uit het register (als dat er is)."""
    if not waarde:
        return None
    entry = er.async_get(hass).async_get(waarde)
    return entry.id if entry is not None else waarde


def naar_id(hass: HomeAssistant, waarde: str | None) -> str | None:
    """Vast nummer of entity-ID naar de huidige entity-ID (None als hij weg is)."""
    if not waarde:
        return None
    return er.async_resolve_entity_id(er.async_get(hass), waarde)


def _omzetten(hass: HomeAssistant, cfg: dict[str, Any], functie) -> dict[str, Any]:
    uit = copy.deepcopy(dict(cfg))
    for sleutel in ENKEL:
        if sleutel in uit:
            uit[sleutel] = functie(hass, uit[sleutel])
    for sleutel in LIJST:
        if sleutel in uit:
            uit[sleutel] = [w for w in (functie(hass, x) for x in uit[sleutel] or []) if w]
    if K_GROEPEN in uit:
        for g in uit[K_GROEPEN] or []:
            for sleutel in PER_GROEP:
                if sleutel in g:
                    g[sleutel] = functie(hass, g[sleutel])
    return uit


def cfg_naar_vast(hass: HomeAssistant, cfg: dict[str, Any]) -> dict[str, Any]:
    """Alle verwijzingen naar vaste nummers, om te bewaren."""
    return _omzetten(hass, cfg, naar_vast)


def cfg_naar_ids(hass: HomeAssistant, cfg: dict[str, Any]) -> dict[str, Any]:
    """Alle verwijzingen naar de huidige entity-ID's, om te tonen."""
    return _omzetten(hass, cfg, naar_id)
