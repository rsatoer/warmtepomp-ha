"""De wizard (en Configureren) van de integratie Warmtepomp."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, selector as sel

from .const import (
    CONTRACT_VARIABEL,
    CONTRACTEN,
    K_B_AVOND_GRENS,
    K_B_AVOND_TIJD,
    K_B_EEN_KEER,
    K_B_LAADVERMOGEN,
    K_B_NACHT_TOT,
    K_B_NACHT_VAN,
    K_B_REDEN,
    K_B_REGIE,
    K_B_S6,
    K_B_WORDT_GELADEN,
    K_B_ZON_START,
    K_CONTRACT,
    K_DAG_TOT,
    K_DAG_VAN,
    K_DAL_TOT,
    K_DAL_VAN,
    K_DAL_WEEKEND,
    K_GRENS_NORMAAL,
    K_GRENS_WACHT,
    K_MIN_STARTGRENS,
    K_DOEL_PLAN,
    K_WEEKEND_OM,
    K_NACHT_TOT,
    K_NACHT_VAN,
    K_NORDPOOL,
    K_NORDPOOL_GEBIED,
    K_OCHTEND_OM,
    K_OPSLAG,
    K_OPT_KAART,
    K_OPT_LOGBOEK,
    K_OPT_OPRUIM,
    K_PRIJS_DAL,
    K_PRIJS_NORMAAL,
    K_STAND_BOILER,
    K_TERUGLEVER,
    K_WEEKEND_OVERDAG,
    K_ZON_DREMPEL,
    K_ZON_MORGEN,
    K_ZON_VANDAAG,
    STANDAARD_DAG_TOT,
    STANDAARD_DAG_VAN,
    STANDAARD_DAL_TOT,
    STANDAARD_DAL_VAN,
    STANDAARD_MIN_STARTGRENS,
    STANDAARD_DOEL_PLAN,
    STANDAARD_WEEKEND_OM,
    STANDAARD_GRENS_NORMAAL,
    STANDAARD_GRENS_WACHT,
    STANDAARD_NACHT_TOT,
    STANDAARD_NACHT_VAN,
    STANDAARD_OCHTEND_OM,
    STANDAARD_ZON_DREMPEL,
)
from .verwijzing import cfg_naar_ids, cfg_naar_vast
from .const import (
    DOMAIN,
    G_BODEM,
    G_COMFORT,
    G_LAAG,
    G_NAAM,
    G_REGELEN,
    G_SCHEMA,
    G_TEMP,
    G_TOESLAG,
    G_VOCHT,
    G_VOCHTGRENS,
    GROEPEN,
    K_BATTERIJ_GRENS,
    K_BEVESTIGEN,
    K_BEWEGING_MIN,
    K_BEWEGINGEN,
    K_CONTROLLER_MELDING,
    K_DIENST,
    K_GEMETEN,
    K_GEWENST,
    K_GROEPEN,
    K_KAMERREGELING,
    K_KOELVRAAG,
    K_MELDING,
    K_MELDING_2,
    K_NIET_NAAR,
    K_PERSOON_1,
    K_PERSOON_2,
    K_MELDING_ACTIEF,
    K_OFFLINE_MIN,
    K_ONDERHOUD_BEZIG,
    K_PERSONEN,
    K_SOORTEN,
    K_STAND,
    K_STAND_MELDINGEN,
    K_STAND_WOONKAMER,
    K_STIL_TOT,
    K_STIL_VAN,
    K_TAAL,
    K_TELEFOON_2_SOORTEN,
    K_TELEFOON_SOORTEN,
    K_TTS,
    K_VAKANTIE,
    K_VAKANTIE_TEMP,
    K_VERWARMEN,
    K_WOONKAMER_GROEP,
    SOORTEN,
    SPEAKERS,
    STAND_MEEKIJKEN,
    STANDAARD_BATTERIJ_GRENS,
    STANDAARD_BEWEGING_MIN,
    STANDAARD_DIENST,
    STANDAARD_GROEPEN,
    STANDAARD_OFFLINE_MIN,
    STANDAARD_SOORTEN,
    STANDAARD_STIL_TOT,
    STANDAARD_STIL_VAN,
    STANDAARD_TAAL,
    STANDAARD_VAKANTIE_TEMP,
    STANDAARD_WOONKAMER_GROEP,
    STANDEN,
    TEMP_MAX,
    TEMP_MIN,
    ZOEKWOORDEN,
    k_speaker,
    k_speaker_beweging,
)

ONDERDEEL = "onderdeel"


# ---------------------------------------------------------------- voorstellen
def _diensten(hass: HomeAssistant) -> list[str]:
    """De acties van ESPHome-apparaten die kamers kunnen ontvangen."""
    return sorted(d for d in hass.services.async_services_for_domain("esphome") if d.endswith("_kamers"))


def _eerste(ids: list[str], voorkeur: str = "") -> str | None:
    ids = sorted(ids, key=lambda e: (0 if voorkeur and voorkeur in e else 1, len(e), e))
    return ids[0] if ids else None


def _zoek(hass: HomeAssistant, domein: str, *, eindigt: str = "", bevat: list[str] | None = None,
          device_class: list[str] | None = None, voorkeur: str = "") -> str | None:
    kandidaten = {s.entity_id: s.attributes.get("device_class") for s in hass.states.async_all(domein)}
    if not device_class:
        # Ook wat (nog) geen toestand heeft, bijvoorbeeld vlak na het opstarten.
        for e in er.async_get(hass).entities.values():
            if e.entity_id.split(".")[0] == domein:
                kandidaten.setdefault(e.entity_id, None)
    gevonden = []
    for entity_id, klasse in kandidaten.items():
        eid = entity_id.lower()
        if eindigt and not eid.endswith(eindigt):
            continue
        if bevat and not any(w in eid for w in bevat):
            continue
        if device_class and klasse not in device_class:
            continue
        gevonden.append(entity_id)
    return _eerste(gevonden, voorkeur)


def _bestaat(hass: HomeAssistant, entity_id: str) -> str | None:
    return entity_id if hass.states.get(entity_id) is not None else None


def _getal_van(hass: HomeAssistant, entity_id: str, standaard: float) -> float:
    s = hass.states.get(entity_id)
    try:
        return float(s.state) if s is not None else standaard
    except (TypeError, ValueError):
        return standaard


def voorstel_controller(hass: HomeAssistant) -> dict[str, Any]:
    diensten = _diensten(hass)
    return {
        K_DIENST: STANDAARD_DIENST if STANDAARD_DIENST in diensten else (diensten[0] if diensten else STANDAARD_DIENST),
        K_KAMERREGELING: _zoek(hass, "sensor", eindigt="_kamerregeling", voorkeur="warmtepomp"),
        K_VAKANTIE: _zoek(hass, "switch", eindigt="_vakantie", bevat=["warmtepomp"]),
        K_GEMETEN: _zoek(hass, "number", eindigt="_gemeten_temperatuur_woonkamer", voorkeur="warmtepomp"),
        K_GEWENST: _zoek(hass, "number", eindigt="_gewenste_temperatuur_woonkamer", voorkeur="warmtepomp"),
        K_VERWARMEN: _zoek(hass, "switch", eindigt="_verwarmen_toegestaan", bevat=["warmtepomp"]),
        K_KOELVRAAG: _zoek(hass, "switch", eindigt="_koelvraag", bevat=["warmtepomp"]),
        K_WOONKAMER_GROEP: STANDAARD_WOONKAMER_GROEP,
        **voorstel_controller_meldingen(hass),
    }


def voorstel_controller_meldingen(hass: HomeAssistant) -> dict[str, Any]:
    """De vier entiteiten van de controller voor de meldingen."""
    return {
        K_CONTROLLER_MELDING: _zoek(hass, "sensor", eindigt="_melding", bevat=["warmtepomp"]),
        K_MELDING_ACTIEF: _zoek(hass, "binary_sensor", eindigt="_melding_actief", bevat=["warmtepomp"]),
        K_ONDERHOUD_BEZIG: _zoek(hass, "binary_sensor", eindigt="_onderhoud_bezig", bevat=["warmtepomp"]),
        K_BEVESTIGEN: _zoek(hass, "button", eindigt="_melding_bevestigen", bevat=["warmtepomp"]),
    }


def voorstel_groep(hass: HomeAssistant, nr: int, eerder: list[dict[str, Any]]) -> dict[str, Any]:
    """Een eerste voorstel voor een groep, uit wat er al in Home Assistant staat."""
    g = dict(STANDAARD_GROEPEN[nr - 1])
    g[G_REGELEN] = True
    woorden = ZOEKWOORDEN[nr - 1]
    if nr == 6 and len(eerder) >= 5 and eerder[4].get(G_TEMP):
        # De keuken deelt de sensor van de woonkamer.
        g[G_TEMP] = eerder[4].get(G_TEMP)
        g[G_VOCHT] = eerder[4].get(G_VOCHT)
    else:
        g[G_TEMP] = _zoek(hass, "sensor", bevat=woorden, device_class=["temperature"], voorkeur="klimaat")
        g[G_VOCHT] = _zoek(hass, "sensor", bevat=woorden, device_class=["humidity"], voorkeur="klimaat")
    if nr in (5, 6):
        # Overnemen van de helpers van de woonkamer-blueprint, als die er zijn.
        g[G_COMFORT] = _getal_van(hass, "input_number.woonkamer_comfort", g[G_COMFORT])
        g[G_LAAG] = _getal_van(hass, "input_number.woonkamer_laag", g[G_LAAG])
        g[G_TOESLAG] = _getal_van(hass, "input_number.woonkamer_toeslag_thuis", g[G_TOESLAG])
        g[G_SCHEMA] = _bestaat(hass, "schedule.warmtepomp_comfort")
    else:
        g[G_SCHEMA] = None
    return g


def _telefoons(hass: HomeAssistant, *ook: Any) -> list[str]:
    """Alleen telefoons (mobile_app_...). Iets anders kan nog met zelf intypen; wat al gekozen is, blijft zichtbaar."""
    lijst = sorted(d for d in hass.services.async_services_for_domain("notify") if d.startswith("mobile_app_"))
    for waarde in ook:
        if waarde and waarde not in lijst:
            lijst.append(waarde)
    return lijst


def voorstel_aanwezigheid(hass: HomeAssistant) -> dict[str, Any]:
    personen = sorted(s.entity_id for s in hass.states.async_all("person"))
    beweging = _zoek(hass, "binary_sensor", bevat=["woonkamer"], device_class=["motion", "occupancy", "presence"])
    return {
        K_PERSONEN: personen,
        K_BEWEGINGEN: [beweging] if beweging else [],
        K_BEWEGING_MIN: STANDAARD_BEWEGING_MIN,
        K_VAKANTIE_TEMP: _getal_van(hass, "input_number.woonkamer_vakantie", STANDAARD_VAKANTIE_TEMP),
    }


def voorstel_meldingen(hass: HomeAssistant) -> dict[str, Any]:
    return {
        K_SOORTEN: list(STANDAARD_SOORTEN),
        K_BATTERIJ_GRENS: STANDAARD_BATTERIJ_GRENS,
        K_OFFLINE_MIN: STANDAARD_OFFLINE_MIN,
    }


def _met_app(hass: HomeAssistant) -> list[str]:
    """Personen met minstens één apparaat met de Home Assistant-app."""
    from .meldingen import apparaten_van  # noqa: PLC0415

    return [s.entity_id for s in sorted(hass.states.async_all("person"), key=lambda s: s.entity_id)
            if apparaten_van(hass, s.entity_id)]


def voorstel_telefoon(hass: HomeAssistant) -> dict[str, Any]:
    """Persoon 1: de enige met de app (of de eerste). Zonder personen met de app: de telefoon zelf."""
    personen = _met_app(hass)
    telefoons = _telefoons(hass)
    return {
        K_PERSOON_1: personen[0] if personen else None,
        K_MELDING: None if personen else (telefoons[0] if len(telefoons) == 1 else None),
        K_TELEFOON_SOORTEN: list(SOORTEN),
        K_PERSOON_2: None,
        K_MELDING_2: None,
        K_TELEFOON_2_SOORTEN: list(SOORTEN),
        K_NIET_NAAR: [],
    }


def voorstel_speakers(hass: HomeAssistant) -> dict[str, Any]:
    """De spraakdienst en de stille uren; de speakers kies je zelf."""
    tts = sorted(s.entity_id for s in hass.states.async_all("tts"))
    tts.sort(key=lambda e: 0 if "google" in e else 1)
    return {
        K_TTS: tts[0] if tts else None,
        K_TAAL: STANDAARD_TAAL,
        K_STIL_VAN: STANDAARD_STIL_VAN,
        K_STIL_TOT: STANDAARD_STIL_TOT,
    }


# ---------------------------------------------------------------- formulieren
def _getal(minimum: float, maximum: float, stap: float, eenheid: str) -> sel.NumberSelector:
    return sel.NumberSelector(
        sel.NumberSelectorConfig(
            min=minimum, max=maximum, step=stap, unit_of_measurement=eenheid,
            mode=sel.NumberSelectorMode.BOX,
        )
    )


def _entiteit(domein: str, device_class: str | list[str] | None = None, meer: bool = False) -> sel.EntitySelector:
    filt: sel.EntityFilterSelectorConfig = {"domain": domein}
    if device_class:
        filt["device_class"] = device_class
    return sel.EntitySelector(sel.EntitySelectorConfig(filter=filt, multiple=meer))


def _voorstel(waarde: Any) -> dict[str, Any]:
    return {"suggested_value": waarde} if waarde not in (None, "", []) else {}


def schema_controller(hass: HomeAssistant, w: dict[str, Any]) -> vol.Schema:
    diensten = _diensten(hass)
    if w.get(K_DIENST) and w[K_DIENST] not in diensten:
        diensten.append(w[K_DIENST])
    return vol.Schema(
        {
            vol.Required(K_DIENST, default=w.get(K_DIENST) or STANDAARD_DIENST): sel.SelectSelector(
                sel.SelectSelectorConfig(options=diensten or [STANDAARD_DIENST], custom_value=True,
                                         mode=sel.SelectSelectorMode.DROPDOWN)
            ),
            vol.Optional(K_KAMERREGELING, description=_voorstel(w.get(K_KAMERREGELING))): _entiteit("sensor"),
            vol.Optional(K_VAKANTIE, description=_voorstel(w.get(K_VAKANTIE))): _entiteit(["switch", "input_boolean"]),
            vol.Required(K_WOONKAMER_GROEP, default=str(w.get(K_WOONKAMER_GROEP) or STANDAARD_WOONKAMER_GROEP)):
                sel.SelectSelector(sel.SelectSelectorConfig(options=[str(n) for n in range(1, GROEPEN + 1)],
                                                            mode=sel.SelectSelectorMode.DROPDOWN)),
            vol.Optional(K_GEMETEN, description=_voorstel(w.get(K_GEMETEN))): _entiteit("number"),
            vol.Optional(K_GEWENST, description=_voorstel(w.get(K_GEWENST))): _entiteit("number"),
            vol.Optional(K_VERWARMEN, description=_voorstel(w.get(K_VERWARMEN))): _entiteit("switch"),
            vol.Optional(K_KOELVRAAG, description=_voorstel(w.get(K_KOELVRAAG))): _entiteit("switch"),
            vol.Optional(K_CONTROLLER_MELDING, description=_voorstel(w.get(K_CONTROLLER_MELDING))): _entiteit("sensor"),
            vol.Optional(K_MELDING_ACTIEF, description=_voorstel(w.get(K_MELDING_ACTIEF))): _entiteit("binary_sensor"),
            vol.Optional(K_ONDERHOUD_BEZIG, description=_voorstel(w.get(K_ONDERHOUD_BEZIG))): _entiteit("binary_sensor"),
            vol.Optional(K_BEVESTIGEN, description=_voorstel(w.get(K_BEVESTIGEN))): _entiteit("button"),
        }
    )


def schema_groep(g: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(G_REGELEN, default=bool(g.get(G_REGELEN, True))): sel.BooleanSelector(),
            vol.Required(G_NAAM, default=str(g.get(G_NAAM) or "")): sel.TextSelector(),
            vol.Optional(G_TEMP, description=_voorstel(g.get(G_TEMP))): _entiteit("sensor", "temperature"),
            vol.Optional(G_VOCHT, description=_voorstel(g.get(G_VOCHT))): _entiteit("sensor", "humidity"),
            vol.Required(G_COMFORT, default=float(g.get(G_COMFORT, 20.0))): _getal(TEMP_MIN, TEMP_MAX, 0.5, "°C"),
            vol.Required(G_LAAG, default=float(g.get(G_LAAG, 18.0))): _getal(TEMP_MIN, TEMP_MAX, 0.5, "°C"),
            vol.Optional(G_SCHEMA, description=_voorstel(g.get(G_SCHEMA))): _entiteit("schedule"),
            vol.Required(G_TOESLAG, default=float(g.get(G_TOESLAG, 0.0))): _getal(0, 3, 0.5, "°C"),
            vol.Required(G_BODEM, default=float(g.get(G_BODEM, 15.0))): _getal(TEMP_MIN, 20, 0.5, "°C"),
            vol.Required(G_VOCHTGRENS, default=float(g.get(G_VOCHTGRENS, 75))): _getal(0, 100, 5, "%"),
        }
    )


def schema_aanwezigheid(hass: HomeAssistant, w: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(K_PERSONEN, description=_voorstel(w.get(K_PERSONEN))): _entiteit("person", meer=True),
            vol.Optional(K_BEWEGINGEN, description=_voorstel(w.get(K_BEWEGINGEN))): _entiteit(
                "binary_sensor", ["motion", "occupancy", "presence"], meer=True
            ),
            vol.Required(K_BEWEGING_MIN, default=float(w.get(K_BEWEGING_MIN, STANDAARD_BEWEGING_MIN))): _getal(0, 240, 5, "min"),
            vol.Required(K_VAKANTIE_TEMP, default=float(w.get(K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP))): _getal(TEMP_MIN, 20, 0.5, "°C"),
        }
    )


def _soorten_keuze() -> sel.SelectSelector:
    return sel.SelectSelector(
        sel.SelectSelectorConfig(options=list(SOORTEN), multiple=True, translation_key="melding_soorten",
                                 mode=sel.SelectSelectorMode.LIST)
    )


def schema_meldingen(w: dict[str, Any]) -> vol.Schema:
    soorten = w.get(K_SOORTEN)
    return vol.Schema(
        {
            vol.Optional(K_SOORTEN, default=list(STANDAARD_SOORTEN if soorten is None else soorten)): _soorten_keuze(),
            vol.Required(K_BATTERIJ_GRENS, default=float(w.get(K_BATTERIJ_GRENS, STANDAARD_BATTERIJ_GRENS))):
                _getal(5, 50, 5, "%"),
            vol.Required(K_OFFLINE_MIN, default=float(w.get(K_OFFLINE_MIN, STANDAARD_OFFLINE_MIN))):
                _getal(1, 60, 1, "min"),
        }
    )


def schema_telefoon(hass: HomeAssistant, w: dict[str, Any]) -> vol.Schema:
    """Persoon 1 en 2 (elk met de soorten die erheen gaan) en de apparaten die niets krijgen."""
    from .meldingen import apparaten_van, persoon_van_dienst  # noqa: PLC0415

    niet = [str(d) for d in w.get(K_NIET_NAAR) or []]
    telefoons = _telefoons(hass, *niet)
    # De echte naam van het apparaat, met van wie het is (de app koppelt het aan de persoon).
    namen: dict[str, str] = {}
    for p in hass.states.async_all("person"):
        wie = p.attributes.get("friendly_name") or p.entity_id
        for dienst, naam in apparaten_van(hass, p.entity_id):
            namen.setdefault(dienst, f"{naam} ({wie})")
    opties = [
        sel.SelectOptionDict(value=d, label=namen.get(d) or d.removeprefix("mobile_app_").replace("_", " "))
        for d in telefoons
    ]
    # Overstap: stond er nog een telefoon, dan de persoon bij die telefoon voorstellen.
    p1 = w.get(K_PERSOON_1) or persoon_van_dienst(hass, w.get(K_MELDING))
    p2 = w.get(K_PERSOON_2) or persoon_van_dienst(hass, w.get(K_MELDING_2))
    persoon = _entiteit("person")
    een, twee = w.get(K_TELEFOON_SOORTEN), w.get(K_TELEFOON_2_SOORTEN)
    return vol.Schema(
        {
            vol.Optional(K_PERSOON_1, description=_voorstel(p1)): persoon,
            vol.Optional(K_TELEFOON_SOORTEN, default=list(SOORTEN if een is None else een)): _soorten_keuze(),
            vol.Optional(K_PERSOON_2, description=_voorstel(p2)): persoon,
            vol.Optional(K_TELEFOON_2_SOORTEN, default=list(SOORTEN if twee is None else twee)): _soorten_keuze(),
            vol.Optional(K_NIET_NAAR, default=niet): sel.SelectSelector(
                sel.SelectSelectorConfig(options=opties, multiple=True, mode=sel.SelectSelectorMode.LIST)
            ),
        }
    )


def schema_speakers(w: dict[str, Any]) -> vol.Schema:
    velden: dict[Any, Any] = {
        vol.Optional(K_TTS, description=_voorstel(w.get(K_TTS))): _entiteit("tts"),
        vol.Required(K_TAAL, default=str(w.get(K_TAAL) or STANDAARD_TAAL)): sel.TextSelector(),
        vol.Required(K_STIL_VAN, default=str(w.get(K_STIL_VAN) or STANDAARD_STIL_VAN)): sel.TimeSelector(),
        vol.Required(K_STIL_TOT, default=str(w.get(K_STIL_TOT) or STANDAARD_STIL_TOT)): sel.TimeSelector(),
    }
    for n in range(1, SPEAKERS + 1):
        velden[vol.Optional(k_speaker(n), description=_voorstel(w.get(k_speaker(n))))] = _entiteit("media_player")
        velden[vol.Optional(k_speaker_beweging(n), description=_voorstel(w.get(k_speaker_beweging(n))))] = _entiteit(
            "binary_sensor", ["motion", "occupancy", "presence"]
        )
    return vol.Schema(velden)


# ---------------------------------------------------------------- I3b
def _nordpool_entries(hass: HomeAssistant) -> list[sel.SelectOptionDict]:
    entries = getattr(hass.config_entries, "async_entries", None)
    lijst = entries("nordpool") if callable(entries) else []
    return [sel.SelectOptionDict(value=e.entry_id, label=e.title or e.entry_id) for e in lijst]


def voorstel_energie(hass: HomeAssistant) -> dict[str, Any]:
    oud = hass.states.get("input_select.energiecontract")
    contract = str(oud.state).lower() if oud is not None else CONTRACT_VARIABEL
    np = _nordpool_entries(hass)
    return {
        K_CONTRACT: contract if contract in CONTRACTEN else CONTRACT_VARIABEL,
        K_PRIJS_NORMAAL: None,
        K_PRIJS_DAL: None,
        K_DAL_VAN: STANDAARD_DAL_VAN,
        K_DAL_TOT: STANDAARD_DAL_TOT,
        K_DAL_WEEKEND: True,
        K_TERUGLEVER: None,
        K_NORDPOOL: np[0]["value"] if np else None,
        K_NORDPOOL_GEBIED: "NL",
        K_OPSLAG: None,
    }


def voorstel_boiler(hass: HomeAssistant) -> dict[str, Any]:
    """Uit de helpers van de oude boiler-automatisering, en Forecast.Solar."""
    weekend = hass.states.get("input_boolean.boiler_weekend_overdag")
    return {
        K_ZON_VANDAAG: _zoek(hass, "sensor", eindigt="energy_production_today"),
        K_ZON_MORGEN: _zoek(hass, "sensor", eindigt="energy_production_tomorrow"),
        K_ZON_DREMPEL: _getal_van(hass, "input_number.boiler_zon_drempel", STANDAARD_ZON_DREMPEL),
        K_WEEKEND_OVERDAG: weekend is not None and weekend.state == "on",
        K_WEEKEND_OM: STANDAARD_WEEKEND_OM,
        K_DOEL_PLAN: STANDAARD_DOEL_PLAN,
        K_GRENS_NORMAAL: STANDAARD_GRENS_NORMAAL,
        K_GRENS_WACHT: STANDAARD_GRENS_WACHT,
        K_MIN_STARTGRENS: STANDAARD_MIN_STARTGRENS,
        K_NACHT_VAN: STANDAARD_NACHT_VAN,
        K_NACHT_TOT: STANDAARD_NACHT_TOT,
        K_DAG_VAN: STANDAARD_DAG_VAN,
        K_DAG_TOT: STANDAARD_DAG_TOT,
        K_OCHTEND_OM: STANDAARD_OCHTEND_OM,
        K_OPT_KAART: False,
        K_OPT_LOGBOEK: False,
        K_OPT_OPRUIM: False,
    }


BOILER_ZOEK = {
    K_B_S6: ("sensor", "_boiler_s6"),
    K_B_REGIE: ("switch", "_boiler_regelen_door_esp"),
    K_B_WORDT_GELADEN: ("binary_sensor", "_boiler_wordt_geladen"),
    K_B_NACHT_VAN: ("number", "_nachtladen_van"),
    K_B_NACHT_TOT: ("number", "_nachtladen_tot"),
    K_B_AVOND_TIJD: ("number", "_avondcheck_om"),
    K_B_AVOND_GRENS: ("number", "_avondcheck_s_nachts_laden_onder"),
    K_B_ZON_START: ("number", "_zonneladen_start_bij_teruglevering"),
    K_B_EEN_KEER: ("button", "_boiler_een_keer_laden"),
    K_B_REDEN: ("sensor", "_boiler_laden_reden"),
    K_B_LAADVERMOGEN: ("sensor", "_laadvermogen_boiler_gemeten"),
}


def voorstel_boiler_controller(hass: HomeAssistant) -> dict[str, Any]:
    return {k: _zoek(hass, d, eindigt=e, bevat=["warmtepomp"]) for k, (d, e) in BOILER_ZOEK.items()}


def _prijsveld(minimum: float = 0.0) -> sel.NumberSelector:
    return sel.NumberSelector(sel.NumberSelectorConfig(
        min=minimum, max=2, step=0.001, unit_of_measurement="€/kWh", mode=sel.NumberSelectorMode.BOX))


def schema_energie(hass: HomeAssistant, w: dict[str, Any]) -> vol.Schema:
    np = _nordpool_entries(hass)
    if w.get(K_NORDPOOL) and w[K_NORDPOOL] not in [o["value"] for o in np]:
        np.append(sel.SelectOptionDict(value=w[K_NORDPOOL], label=w[K_NORDPOOL]))
    return vol.Schema({
        vol.Required(K_CONTRACT, default=w.get(K_CONTRACT) or CONTRACT_VARIABEL): sel.SelectSelector(
            sel.SelectSelectorConfig(options=list(CONTRACTEN), translation_key="contract",
                                     mode=sel.SelectSelectorMode.LIST)),
        vol.Optional(K_PRIJS_NORMAAL, description=_voorstel(w.get(K_PRIJS_NORMAAL))): _prijsveld(),
        vol.Optional(K_PRIJS_DAL, description=_voorstel(w.get(K_PRIJS_DAL))): _prijsveld(),
        vol.Required(K_DAL_VAN, default=str(w.get(K_DAL_VAN) or STANDAARD_DAL_VAN)): sel.TimeSelector(),
        vol.Required(K_DAL_TOT, default=str(w.get(K_DAL_TOT) or STANDAARD_DAL_TOT)): sel.TimeSelector(),
        vol.Required(K_DAL_WEEKEND, default=bool(w.get(K_DAL_WEEKEND, True))): sel.BooleanSelector(),
        vol.Optional(K_TERUGLEVER, description=_voorstel(w.get(K_TERUGLEVER))): _prijsveld(-1.0),
        vol.Optional(K_NORDPOOL, description=_voorstel(w.get(K_NORDPOOL))): sel.SelectSelector(
            sel.SelectSelectorConfig(options=np, custom_value=True, mode=sel.SelectSelectorMode.DROPDOWN)),
        vol.Required(K_NORDPOOL_GEBIED, default=str(w.get(K_NORDPOOL_GEBIED) or "NL")): sel.TextSelector(),
        vol.Optional(K_OPSLAG, description=_voorstel(w.get(K_OPSLAG))): _prijsveld(),
    })


def schema_boiler(w: dict[str, Any]) -> vol.Schema:
    def tijd(k: str, standaard: str) -> tuple[Any, Any]:
        return vol.Required(k, default=str(w.get(k) or standaard)), sel.TimeSelector()

    velden: dict[Any, Any] = {
        vol.Optional(K_ZON_VANDAAG, description=_voorstel(w.get(K_ZON_VANDAAG))): _entiteit("sensor"),
        vol.Optional(K_ZON_MORGEN, description=_voorstel(w.get(K_ZON_MORGEN))): _entiteit("sensor"),
        vol.Required(K_ZON_DREMPEL, default=float(w.get(K_ZON_DREMPEL, STANDAARD_ZON_DREMPEL))): _getal(0, 100, 0.5, "kWh"),
        vol.Required(K_WEEKEND_OVERDAG, default=bool(w.get(K_WEEKEND_OVERDAG))): sel.BooleanSelector(),
        vol.Required(K_WEEKEND_OM, default=str(w.get(K_WEEKEND_OM) or STANDAARD_WEEKEND_OM)): sel.TimeSelector(),
        vol.Required(K_DOEL_PLAN, default=float(w.get(K_DOEL_PLAN, STANDAARD_DOEL_PLAN))): _getal(40, 52, 0.5, "°C"),
        vol.Required(K_GRENS_NORMAAL, default=float(w.get(K_GRENS_NORMAAL, STANDAARD_GRENS_NORMAAL))): _getal(30, 51, 0.5, "°C"),
        vol.Required(K_GRENS_WACHT, default=float(w.get(K_GRENS_WACHT, STANDAARD_GRENS_WACHT))): _getal(30, 51, 0.5, "°C"),
        vol.Required(K_MIN_STARTGRENS, default=float(w.get(K_MIN_STARTGRENS, STANDAARD_MIN_STARTGRENS))):
            _getal(0.5, 8, 0.1, "kW"),
    }
    for k, s in ((K_NACHT_VAN, STANDAARD_NACHT_VAN), (K_NACHT_TOT, STANDAARD_NACHT_TOT), (K_DAG_VAN, STANDAARD_DAG_VAN),
                 (K_DAG_TOT, STANDAARD_DAG_TOT), (K_OCHTEND_OM, STANDAARD_OCHTEND_OM)):
        sleutel, selector = tijd(k, s)
        velden[sleutel] = selector
    for k in (K_OPT_KAART, K_OPT_LOGBOEK, K_OPT_OPRUIM):
        velden[vol.Required(k, default=bool(w.get(k)))] = sel.BooleanSelector()
    return vol.Schema(velden)


def schema_boiler_controller(w: dict[str, Any]) -> vol.Schema:
    return vol.Schema({
        vol.Optional(k, description=_voorstel(w.get(k))): _entiteit(d) for k, (d, _e) in BOILER_ZOEK.items()
    })


def energie_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    def prijs(k: str) -> float | None:
        v = invoer.get(k)
        return None if v in (None, "") else float(v)

    return {
        K_CONTRACT: invoer.get(K_CONTRACT) if invoer.get(K_CONTRACT) in CONTRACTEN else CONTRACT_VARIABEL,
        K_PRIJS_NORMAAL: prijs(K_PRIJS_NORMAAL),
        K_PRIJS_DAL: prijs(K_PRIJS_DAL),
        K_DAL_VAN: str(invoer.get(K_DAL_VAN) or STANDAARD_DAL_VAN),
        K_DAL_TOT: str(invoer.get(K_DAL_TOT) or STANDAARD_DAL_TOT),
        K_DAL_WEEKEND: bool(invoer.get(K_DAL_WEEKEND)),
        K_TERUGLEVER: prijs(K_TERUGLEVER),
        K_NORDPOOL: invoer.get(K_NORDPOOL) or None,
        K_NORDPOOL_GEBIED: str(invoer.get(K_NORDPOOL_GEBIED) or "NL").strip().upper() or "NL",
        K_OPSLAG: prijs(K_OPSLAG),
    }


def boiler_uit_invoer(invoer: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    uit: dict[str, Any] = {
        K_ZON_VANDAAG: invoer.get(K_ZON_VANDAAG) or None,
        K_ZON_MORGEN: invoer.get(K_ZON_MORGEN) or None,
        K_ZON_DREMPEL: float(invoer[K_ZON_DREMPEL]),
        K_WEEKEND_OVERDAG: bool(invoer.get(K_WEEKEND_OVERDAG)),
        K_GRENS_NORMAAL: float(invoer[K_GRENS_NORMAAL]),
        K_GRENS_WACHT: float(invoer[K_GRENS_WACHT]),
        K_MIN_STARTGRENS: float(invoer[K_MIN_STARTGRENS]),
        K_DOEL_PLAN: float(invoer.get(K_DOEL_PLAN, STANDAARD_DOEL_PLAN)),
    }
    for k in (K_NACHT_VAN, K_NACHT_TOT, K_DAG_VAN, K_DAG_TOT, K_OCHTEND_OM):
        uit[k] = str(invoer[k])
    uit[K_WEEKEND_OM] = str(invoer.get(K_WEEKEND_OM) or STANDAARD_WEEKEND_OM)
    for k in (K_OPT_KAART, K_OPT_LOGBOEK, K_OPT_OPRUIM):
        uit[k] = bool(invoer.get(k))
    fouten = {K_GRENS_WACHT: "wacht_boven_normaal"} if uit[K_GRENS_WACHT] > uit[K_GRENS_NORMAAL] else {}
    return uit, fouten


def boiler_controller_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    return {k: invoer.get(k) or None for k in BOILER_ZOEK}


def schema_stand(stand: str, stand_woonkamer: str, stand_meldingen: str,
                 stand_boiler: str = STAND_MEEKIJKEN) -> vol.Schema:
    def keuze() -> sel.SelectSelector:
        return sel.SelectSelector(
            sel.SelectSelectorConfig(options=list(STANDEN), translation_key="stand", mode=sel.SelectSelectorMode.LIST)
        )

    return vol.Schema(
        {
            vol.Required(K_STAND, default=stand): keuze(),
            vol.Required(K_STAND_WOONKAMER, default=stand_woonkamer): keuze(),
            vol.Required(K_STAND_MELDINGEN, default=stand_meldingen): keuze(),
            vol.Required(K_STAND_BOILER, default=stand_boiler): keuze(),
        }
    )


# ---------------------------------------------------------------- invoer
def controller_uit_invoer(invoer: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    dienst = str(invoer.get(K_DIENST) or "").strip()
    if dienst.startswith("esphome."):
        dienst = dienst[len("esphome."):]
    if not re.fullmatch(r"[a-z0-9_]+", dienst):
        return {}, {K_DIENST: "dienst_ongeldig"}
    try:
        groep = int(invoer.get(K_WOONKAMER_GROEP) or STANDAARD_WOONKAMER_GROEP)
    except (TypeError, ValueError):
        groep = STANDAARD_WOONKAMER_GROEP
    return {
        K_DIENST: dienst,
        K_KAMERREGELING: invoer.get(K_KAMERREGELING) or None,
        K_VAKANTIE: invoer.get(K_VAKANTIE) or None,
        K_WOONKAMER_GROEP: groep if 1 <= groep <= GROEPEN else STANDAARD_WOONKAMER_GROEP,
        K_GEMETEN: invoer.get(K_GEMETEN) or None,
        K_GEWENST: invoer.get(K_GEWENST) or None,
        K_VERWARMEN: invoer.get(K_VERWARMEN) or None,
        K_KOELVRAAG: invoer.get(K_KOELVRAAG) or None,
        K_CONTROLLER_MELDING: invoer.get(K_CONTROLLER_MELDING) or None,
        K_MELDING_ACTIEF: invoer.get(K_MELDING_ACTIEF) or None,
        K_ONDERHOUD_BEZIG: invoer.get(K_ONDERHOUD_BEZIG) or None,
        K_BEVESTIGEN: invoer.get(K_BEVESTIGEN) or None,
    }, {}


def groep_uit_invoer(invoer: dict[str, Any], nr: int) -> tuple[dict[str, Any], dict[str, str]]:
    g = {
        G_REGELEN: bool(invoer.get(G_REGELEN)),
        G_NAAM: str(invoer.get(G_NAAM) or "").strip()[:20] or STANDAARD_GROEPEN[nr - 1][G_NAAM],
        G_TEMP: invoer.get(G_TEMP) or None,
        G_VOCHT: invoer.get(G_VOCHT) or None,
        G_COMFORT: float(invoer[G_COMFORT]),
        G_LAAG: float(invoer[G_LAAG]),
        G_SCHEMA: invoer.get(G_SCHEMA) or None,
        G_TOESLAG: float(invoer[G_TOESLAG]),
        G_BODEM: float(invoer[G_BODEM]),
        G_VOCHTGRENS: float(invoer[G_VOCHTGRENS]),
    }
    fouten: dict[str, str] = {}
    if g[G_REGELEN] and not g[G_TEMP]:
        fouten[G_TEMP] = "temp_nodig"
    if g[G_LAAG] > g[G_COMFORT]:
        fouten[G_LAAG] = "laag_boven_comfort"
    return g, fouten


def aanwezigheid_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    return {
        K_PERSONEN: list(invoer.get(K_PERSONEN) or []),
        K_BEWEGINGEN: list(invoer.get(K_BEWEGINGEN) or []),
        K_BEWEGING_MIN: int(invoer[K_BEWEGING_MIN]),
        K_VAKANTIE_TEMP: float(invoer[K_VAKANTIE_TEMP]),
    }


def meldingen_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    return {
        K_SOORTEN: [s for s in invoer.get(K_SOORTEN) or [] if s in SOORTEN],
        K_BATTERIJ_GRENS: int(invoer[K_BATTERIJ_GRENS]),
        K_OFFLINE_MIN: int(invoer[K_OFFLINE_MIN]),
    }


def telefoon_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    """Personen in plaats van telefoons: de oude telefoon-instellingen gaan leeg."""
    return {
        K_PERSOON_1: invoer.get(K_PERSOON_1) or None,
        K_TELEFOON_SOORTEN: [s for s in invoer.get(K_TELEFOON_SOORTEN) or [] if s in SOORTEN],
        K_PERSOON_2: invoer.get(K_PERSOON_2) or None,
        K_TELEFOON_2_SOORTEN: [s for s in invoer.get(K_TELEFOON_2_SOORTEN) or [] if s in SOORTEN],
        K_NIET_NAAR: [str(d).strip().removeprefix("notify.") for d in invoer.get(K_NIET_NAAR) or [] if str(d).strip()],
        K_MELDING: None,
        K_MELDING_2: None,
    }


def speakers_uit_invoer(invoer: dict[str, Any]) -> dict[str, Any]:
    uit: dict[str, Any] = {
        K_TTS: invoer.get(K_TTS) or None,
        K_TAAL: str(invoer.get(K_TAAL) or STANDAARD_TAAL).strip() or STANDAARD_TAAL,
        K_STIL_VAN: str(invoer.get(K_STIL_VAN) or STANDAARD_STIL_VAN),
        K_STIL_TOT: str(invoer.get(K_STIL_TOT) or STANDAARD_STIL_TOT),
    }
    for n in range(1, SPEAKERS + 1):
        speaker = invoer.get(k_speaker(n)) or None
        uit[k_speaker(n)] = speaker
        # Een bewegingssensor zonder speaker heeft geen zin
        uit[k_speaker_beweging(n)] = (invoer.get(k_speaker_beweging(n)) or None) if speaker else None
    return uit


def _plaats(nr: int, g: dict[str, Any]) -> dict[str, str]:
    return {"nr": str(nr), "kamer": str(g.get(G_NAAM) or f"groep {nr}")}


# ---------------------------------------------------------------- wizard
class WarmtepompConfigFlow(ConfigFlow, domain=DOMAIN):
    """Wizard: controller, zes groepen, aanwezigheid, meldingen, speakers, stand."""

    VERSION = 1
    # 2: verwijzingen als vaste nummers uit het entiteitenregister (0.1.1)
    # 3: woonkamer naar de UVR (0.2.0)
    # 4: meldingen (0.3.0)
    # 5: boiler en energiecontract (0.4.0)
    MINOR_VERSION = 6

    def __init__(self) -> None:
        self._data: dict[str, Any] = {K_GROEPEN: []}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WarmtepompOptionsFlow:
        return WarmtepompOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fouten: dict[str, str] = {}
        if user_input is not None:
            waarden, fouten = controller_uit_invoer(user_input)
            if not fouten:
                self._data.update(waarden)
                return await self.async_step_groep_1()
        w = user_input or voorstel_controller(self.hass)
        return self.async_show_form(
            step_id="user", data_schema=schema_controller(self.hass, w), errors=fouten, last_step=False
        )

    async def _groep(self, nr: int, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        groepen: list[dict[str, Any]] = self._data[K_GROEPEN]
        fouten: dict[str, str] = {}
        if user_input is not None:
            g, fouten = groep_uit_invoer(user_input, nr)
            if not fouten:
                del groepen[nr - 1:]
                groepen.append(g)
                if nr < GROEPEN:
                    return await getattr(self, f"async_step_groep_{nr + 1}")()
                return await self.async_step_aanwezigheid()
            w = {**user_input}
        else:
            w = voorstel_groep(self.hass, nr, groepen)
        return self.async_show_form(
            step_id=f"groep_{nr}", data_schema=schema_groep(w), errors=fouten,
            description_placeholders=_plaats(nr, w), last_step=False,
        )

    async def async_step_groep_1(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(1, user_input)

    async def async_step_groep_2(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(2, user_input)

    async def async_step_groep_3(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(3, user_input)

    async def async_step_groep_4(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(4, user_input)

    async def async_step_groep_5(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(5, user_input)

    async def async_step_groep_6(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(6, user_input)

    async def async_step_aanwezigheid(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(aanwezigheid_uit_invoer(user_input))
            return await self.async_step_meldingen()
        return self.async_show_form(
            step_id="aanwezigheid", data_schema=schema_aanwezigheid(self.hass, voorstel_aanwezigheid(self.hass)),
            last_step=False,
        )

    async def async_step_meldingen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(meldingen_uit_invoer(user_input))
            return await self.async_step_telefoon()
        return self.async_show_form(
            step_id="meldingen", data_schema=schema_meldingen(voorstel_meldingen(self.hass)), last_step=False
        )

    async def async_step_telefoon(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(telefoon_uit_invoer(user_input))
            return await self.async_step_speakers()
        return self.async_show_form(
            step_id="telefoon", data_schema=schema_telefoon(self.hass, voorstel_telefoon(self.hass)), last_step=False
        )

    async def async_step_speakers(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(speakers_uit_invoer(user_input))
            return await self.async_step_energie()
        return self.async_show_form(
            step_id="speakers", data_schema=schema_speakers(voorstel_speakers(self.hass)), last_step=False
        )

    async def async_step_energie(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(energie_uit_invoer(user_input))
            return await self.async_step_boiler()
        return self.async_show_form(
            step_id="energie", data_schema=schema_energie(self.hass, voorstel_energie(self.hass)), last_step=False
        )

    async def async_step_boiler(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fouten: dict[str, str] = {}
        if user_input is not None:
            waarden, fouten = boiler_uit_invoer(user_input)
            if not fouten:
                self._data.update(waarden)
                return await self.async_step_boiler_controller()
        return self.async_show_form(
            step_id="boiler", data_schema=schema_boiler(user_input or voorstel_boiler(self.hass)),
            errors=fouten, last_step=False,
        )

    async def async_step_boiler_controller(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(boiler_controller_uit_invoer(user_input))
            return await self.async_step_stand()
        return self.async_show_form(
            step_id="boiler_controller", data_schema=schema_boiler_controller(voorstel_boiler_controller(self.hass)),
            last_step=False,
        )

    async def async_step_stand(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            for sleutel in (K_STAND, K_STAND_WOONKAMER, K_STAND_MELDINGEN, K_STAND_BOILER):
                stand = user_input.get(sleutel)
                self._data[sleutel] = stand if stand in STANDEN else STAND_MEEKIJKEN
            return self.async_create_entry(title="Warmtepomp", data=cfg_naar_vast(self.hass, self._data))
        return self.async_show_form(
            step_id="stand", data_schema=schema_stand(STAND_MEEKIJKEN, STAND_MEEKIJKEN, STAND_MEEKIJKEN),
            last_step=True,
        )


# ---------------------------------------------------------------- configureren
class WarmtepompOptionsFlow(OptionsFlowWithReload):
    """Achteraf één onderdeel wijzigen. Daarna herlaadt de integratie zichzelf."""

    def _cfg(self) -> dict[str, Any]:
        """De instellingen met de huidige entity-ID's, om te tonen en te wijzigen."""
        return cfg_naar_ids(self.hass, {**self.config_entry.data, **self.config_entry.options})

    def _opslaan(self, cfg: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data=cfg_naar_vast(self.hass, cfg))

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await getattr(self, f"async_step_{user_input[ONDERDEEL]}")()
        cfg = self._cfg()
        groepen = cfg.get(K_GROEPEN) or []
        opties = [sel.SelectOptionDict(value="controller", label="Controller")]
        for nr in range(1, GROEPEN + 1):
            g = groepen[nr - 1] if nr <= len(groepen) else {}
            naam = g.get(G_NAAM) or STANDAARD_GROEPEN[nr - 1][G_NAAM]
            uit = "" if g.get(G_REGELEN) else " (geen regeling)"
            opties.append(sel.SelectOptionDict(value=f"groep_{nr}", label=f"Groep {nr}: {naam}{uit}"))
        opties.append(sel.SelectOptionDict(value="aanwezigheid", label="Aanwezigheid en vakantie"))
        opties.append(sel.SelectOptionDict(value="meldingen", label="Meldingen: welke"))
        opties.append(sel.SelectOptionDict(value="telefoon", label="Meldingen: naar wie"))
        opties.append(sel.SelectOptionDict(value="speakers", label="Meldingen: speakers en stille uren"))
        opties.append(sel.SelectOptionDict(value="energie", label="Energiecontract"))
        opties.append(sel.SelectOptionDict(value="boiler", label="Boiler: plan"))
        opties.append(sel.SelectOptionDict(value="boiler_controller", label="Boiler: controller"))
        schema = vol.Schema(
            {vol.Required(ONDERDEEL): sel.SelectSelector(sel.SelectSelectorConfig(options=opties, mode=sel.SelectSelectorMode.LIST))}
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_controller(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        fouten: dict[str, str] = {}
        if user_input is not None:
            waarden, fouten = controller_uit_invoer(user_input)
            if not fouten:
                cfg.update(waarden)
                return self._opslaan(cfg)
        return self.async_show_form(
            step_id="controller", data_schema=schema_controller(self.hass, user_input or cfg), errors=fouten
        )

    async def _groep(self, nr: int, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        cfg = self._cfg()
        groepen: list[dict[str, Any]] = list(cfg.get(K_GROEPEN) or [])
        while len(groepen) < GROEPEN:
            groepen.append(dict(STANDAARD_GROEPEN[len(groepen)], **{G_REGELEN: False}))
        fouten: dict[str, str] = {}
        if user_input is not None:
            g, fouten = groep_uit_invoer(user_input, nr)
            if not fouten:
                groepen[nr - 1] = g
                cfg[K_GROEPEN] = groepen
                return self._opslaan(cfg)
            w = {**user_input}
        else:
            w = groepen[nr - 1]
        return self.async_show_form(
            step_id=f"groep_{nr}", data_schema=schema_groep(w), errors=fouten,
            description_placeholders=_plaats(nr, w),
        )

    async def async_step_groep_1(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(1, user_input)

    async def async_step_groep_2(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(2, user_input)

    async def async_step_groep_3(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(3, user_input)

    async def async_step_groep_4(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(4, user_input)

    async def async_step_groep_5(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(5, user_input)

    async def async_step_groep_6(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._groep(6, user_input)

    async def async_step_aanwezigheid(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(aanwezigheid_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="aanwezigheid", data_schema=schema_aanwezigheid(self.hass, cfg))

    async def async_step_meldingen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(meldingen_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="meldingen", data_schema=schema_meldingen(cfg))

    async def async_step_telefoon(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(telefoon_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="telefoon", data_schema=schema_telefoon(self.hass, cfg))

    async def async_step_speakers(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(speakers_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="speakers", data_schema=schema_speakers(cfg))

    async def async_step_energie(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(energie_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="energie", data_schema=schema_energie(self.hass, cfg))

    async def async_step_boiler(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        fouten: dict[str, str] = {}
        if user_input is not None:
            waarden, fouten = boiler_uit_invoer(user_input)
            if not fouten:
                cfg.update(waarden)
                return self._opslaan(cfg)
        return self.async_show_form(step_id="boiler", data_schema=schema_boiler(user_input or cfg), errors=fouten)

    async def async_step_boiler_controller(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        cfg = self._cfg()
        if user_input is not None:
            cfg.update(boiler_controller_uit_invoer(user_input))
            return self._opslaan(cfg)
        return self.async_show_form(step_id="boiler_controller", data_schema=schema_boiler_controller(cfg))
