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
    K_BEWEGING_MIN,
    K_BEWEGINGEN,
    K_DIENST,
    K_GEMETEN,
    K_GEWENST,
    K_GROEPEN,
    K_KAMERREGELING,
    K_KOELVRAAG,
    K_MELDING,
    K_PERSONEN,
    K_STAND,
    K_STAND_WOONKAMER,
    K_VAKANTIE,
    K_VAKANTIE_TEMP,
    K_VERWARMEN,
    K_WOONKAMER_GROEP,
    STAND_MEEKIJKEN,
    STANDAARD_BEWEGING_MIN,
    STANDAARD_DIENST,
    STANDAARD_GROEPEN,
    STANDAARD_VAKANTIE_TEMP,
    STANDAARD_WOONKAMER_GROEP,
    STANDEN,
    TEMP_MAX,
    TEMP_MIN,
    ZOEKWOORDEN,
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


def _meldingsdiensten(hass: HomeAssistant) -> list[str]:
    return sorted(d for d in hass.services.async_services_for_domain("notify") if d not in ("notify", "send_message"))


def voorstel_aanwezigheid(hass: HomeAssistant) -> dict[str, Any]:
    personen = sorted(s.entity_id for s in hass.states.async_all("person"))
    telefoons = [d for d in _meldingsdiensten(hass) if d.startswith("mobile_app_")]
    beweging = _zoek(hass, "binary_sensor", bevat=["woonkamer"], device_class=["motion", "occupancy", "presence"])
    return {
        K_PERSONEN: personen,
        K_BEWEGINGEN: [beweging] if beweging else [],
        K_BEWEGING_MIN: STANDAARD_BEWEGING_MIN,
        K_VAKANTIE_TEMP: _getal_van(hass, "input_number.woonkamer_vakantie", STANDAARD_VAKANTIE_TEMP),
        K_MELDING: telefoons[0] if len(telefoons) == 1 else None,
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
    diensten = _meldingsdiensten(hass)
    if w.get(K_MELDING) and w[K_MELDING] not in diensten:
        diensten.append(w[K_MELDING])
    return vol.Schema(
        {
            vol.Optional(K_PERSONEN, description=_voorstel(w.get(K_PERSONEN))): _entiteit("person", meer=True),
            vol.Optional(K_BEWEGINGEN, description=_voorstel(w.get(K_BEWEGINGEN))): _entiteit(
                "binary_sensor", ["motion", "occupancy", "presence"], meer=True
            ),
            vol.Required(K_BEWEGING_MIN, default=float(w.get(K_BEWEGING_MIN, STANDAARD_BEWEGING_MIN))): _getal(0, 240, 5, "min"),
            vol.Required(K_VAKANTIE_TEMP, default=float(w.get(K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP))): _getal(TEMP_MIN, 20, 0.5, "°C"),
            vol.Optional(K_MELDING, description=_voorstel(w.get(K_MELDING))): sel.SelectSelector(
                sel.SelectSelectorConfig(options=diensten, custom_value=True, mode=sel.SelectSelectorMode.DROPDOWN)
            ),
        }
    )


def schema_stand(stand: str, stand_woonkamer: str) -> vol.Schema:
    def keuze() -> sel.SelectSelector:
        return sel.SelectSelector(
            sel.SelectSelectorConfig(options=list(STANDEN), translation_key="stand", mode=sel.SelectSelectorMode.LIST)
        )

    return vol.Schema(
        {
            vol.Required(K_STAND, default=stand): keuze(),
            vol.Required(K_STAND_WOONKAMER, default=stand_woonkamer): keuze(),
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
        K_MELDING: str(invoer.get(K_MELDING) or "").strip().removeprefix("notify.") or None,
    }


def _plaats(nr: int, g: dict[str, Any]) -> dict[str, str]:
    return {"nr": str(nr), "kamer": str(g.get(G_NAAM) or f"groep {nr}")}


# ---------------------------------------------------------------- wizard
class WarmtepompConfigFlow(ConfigFlow, domain=DOMAIN):
    """Wizard: controller, zes groepen, aanwezigheid, stand."""

    VERSION = 1
    # 2: verwijzingen als vaste nummers uit het entiteitenregister (0.1.1)
    # 3: woonkamer naar de UVR (0.2.0)
    MINOR_VERSION = 3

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
            return await self.async_step_stand()
        return self.async_show_form(
            step_id="aanwezigheid", data_schema=schema_aanwezigheid(self.hass, voorstel_aanwezigheid(self.hass)),
            last_step=False,
        )

    async def async_step_stand(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            for sleutel in (K_STAND, K_STAND_WOONKAMER):
                stand = user_input.get(sleutel)
                self._data[sleutel] = stand if stand in STANDEN else STAND_MEEKIJKEN
            return self.async_create_entry(title="Warmtepomp", data=cfg_naar_vast(self.hass, self._data))
        return self.async_show_form(
            step_id="stand", data_schema=schema_stand(STAND_MEEKIJKEN, STAND_MEEKIJKEN), last_step=True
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
