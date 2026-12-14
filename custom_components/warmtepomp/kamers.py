"""Regeling per kamer: het doel per kamer en de gegevens naar de controller.

De integratie rekent per kamer het doel uit (weekschema, toeslag, vakantie,
handmatig) en stuurt elke minuut alle zes groepen naar de controller met de
actie esphome.<controller>_kamers. De controller beslist zelf wat hij ermee
doet: met Regeling Woonkamer, of zonder stelmotoren, verandert er niets aan
de warmtepomp.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.const import STATE_HOME, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .verwijzing import naar_id
from .woonkamer import NaarUVR, WoonkamerSturen, bereken_naar_uvr, getal, oude_automatiseringen
from .const import (
    WIE_HA,
    WIE_WARMTEPOMP,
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
    K_PERSONEN,
    K_STAND,
    K_STAND_WOONKAMER,
    K_VAKANTIE,
    K_VAKANTIE_TEMP,
    K_VERWARMEN,
    K_WOONKAMER_GROEP,
    GEMETEN_ELKE,
    MODUS_AUTO,
    MODUS_HANDMATIG,
    MODUS_KOELEN,
    MODUS_UIT,
    SENSOR_OUD,
    STAND_MEEKIJKEN,
    STAND_REGELEN,
    STAND_UIT,
    STANDAARD_BEWEGING_MIN,
    STANDAARD_DIENST,
    STANDAARD_VAKANTIE_TEMP,
    STANDAARD_WOONKAMER_GROEP,
    STANDEN,
    STUUR_INTERVAL,
    STUUR_WACHT,
    TEMP_MAX,
    TEMP_MIN,
)

_LOGGER = logging.getLogger(__name__)

WACHT_NA_START = timedelta(minutes=2)

ISSUE_NIET_GEVONDEN = "controller_niet_gevonden"
ISSUE_OP_WOONKAMER = "controller_op_woonkamer"
ISSUE_REGELT_AL = "controller_regelt_per_kamer"
ISSUE_OUDE_AAN = "woonkamer_oude_automatisering_aan"
ISSUE_NIEMAND = "woonkamer_niemand"
ISSUE_ONVOLLEDIG = "woonkamer_controller_onvolledig"
ALLE_ISSUES = (ISSUE_NIET_GEVONDEN, ISSUE_OP_WOONKAMER, ISSUE_REGELT_AL, ISSUE_OUDE_AAN, ISSUE_NIEMAND, ISSUE_ONVOLLEDIG)


def dauwpunt(temp: float | None, vocht: float | None) -> float | None:
    """Dauwpunt met de formule van Magnus (dezelfde als de controller)."""
    if temp is None or vocht is None or not 0 < vocht <= 100:
        return None
    a, b = 17.62, 243.12
    g = a * temp / (b + temp) + math.log(vocht / 100.0)
    return round(b * g / (a - g), 1)


def _getal(state: State | None) -> float | None:
    """Een meetwaarde, of None als die er niet is."""
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
        return None
    try:
        waarde = float(state.state)
    except (TypeError, ValueError):
        return None
    return waarde if math.isfinite(waarde) else None


def _laatst(state: State | None) -> datetime | None:
    if state is None:
        return None
    return getattr(state, "last_reported", None) or state.last_updated


def _begrens(waarde: float) -> float:
    return round(min(TEMP_MAX, max(TEMP_MIN, waarde)), 1)


@dataclass
class Kamer:
    """Eén groep op de verdeler met zijn kamer."""

    nr: int
    cfg: dict[str, Any]
    modus: str = MODUS_AUTO
    handmatig: float | None = None
    temp: float | None = None
    vocht: float | None = None
    dauwpunt: float | None = None
    doel: float | None = None
    reden: str = ""
    stand: int = 0

    @property
    def naam(self) -> str:
        return str(self.cfg.get(G_NAAM) or f"Groep {self.nr}")

    @property
    def regelt(self) -> bool:
        """Heeft deze groep een thermostaat (regelen aan)."""
        return bool(self.cfg.get(G_REGELEN))


class KamerRegeling:
    """Rekent alle kamers uit en stuurt ze naar de controller."""

    def __init__(self, hass: HomeAssistant, entry_id: str, cfg: dict[str, Any]) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.cfg = cfg
        groepen = list(cfg.get(K_GROEPEN) or [])
        groepen += [{}] * (GROEPEN - len(groepen))
        self.kamers = [Kamer(nr=i + 1, cfg=dict(groepen[i])) for i in range(GROEPEN)]
        stand = cfg.get(K_STAND, STAND_MEEKIJKEN)
        self.stand: str = stand if stand in STANDEN else STAND_MEEKIJKEN
        stand = cfg.get(K_STAND_WOONKAMER, STAND_MEEKIJKEN)
        self.stand_woonkamer: str = stand if stand in STANDEN else STAND_MEEKIJKEN
        self.woonkamer_groep = int(cfg.get(K_WOONKAMER_GROEP) or STANDAARD_WOONKAMER_GROEP)
        self.naar_uvr = NaarUVR()
        self.uvr_nu: float | None = None
        self.sturen = WoonkamerSturen(hass)
        # De meldingen (fase I3a), door __init__ ingevuld.
        self.meldingen: Any = None
        self.boiler: Any = None  # fase I3b
        # Zet een gewijzigde instelling vast in de config entry (door __init__ ingevuld).
        self.bewaar: Callable[[dict[str, Any]], None] | None = None
        self.thuis = False
        self.beweging = False
        self.vakantie = False
        self.controller_tekst: str | None = None
        self.laatst_gestuurd: dict[str, list] | None = None
        self.laatst_gestuurd_op: datetime | None = None
        self.fout: str | None = None
        self._luisteraars: list[Callable[[], None]] = []
        self._weg: list[Callable[[], None]] = []
        self._volg_weg: Callable[[], None] | None = None
        self._gevolgd: list[str] = []
        self._gepland: Callable[[], None] | None = None
        self._gestart = False
        self._start_op: datetime | None = None

    # ------------------------------------------------------------ instellingen
    @property
    def dienst(self) -> str:
        return str(self.cfg.get(K_DIENST) or STANDAARD_DIENST)

    def kamer(self, nr: int) -> Kamer:
        return self.kamers[nr - 1]

    @property
    def woonkamer(self) -> Kamer | None:
        """De kamer die naar de UVR gaat (de huisthermostaat), als die regelt."""
        if not 1 <= self.woonkamer_groep <= GROEPEN:
            return None
        k = self.kamer(self.woonkamer_groep)
        return k if k.regelt else None

    def controller_ids(self) -> dict[str, str | None]:
        return {
            "gemeten": self.eid(self.cfg.get(K_GEMETEN)),
            "gewenst": self.eid(self.cfg.get(K_GEWENST)),
            "verwarmen": self.eid(self.cfg.get(K_VERWARMEN)),
            "koelvraag": self.eid(self.cfg.get(K_KOELVRAAG)),
        }

    def wie_regelt(self) -> tuple[str, str]:
        """Wie regelt de woonkamer nu echt: Home Assistant, of de UVR op de RAS. Met de uitleg."""
        stand = self.stand_woonkamer
        if stand != STAND_REGELEN:
            return WIE_WARMTEPOMP, (f"Woonkamer staat op {stand.capitalize()}: Home Assistant stuurt geen "
                                    "temperaturen, dus de UVR regelt op de RAS.")
        if self.woonkamer is None:
            return WIE_WARMTEPOMP, "Er is geen woonkamergroep die regelt: de UVR regelt op de RAS."
        ids = self.controller_ids()
        for sleutel in ("gewenst", "gemeten", "verwarmen"):
            if not ids[sleutel]:
                return WIE_WARMTEPOMP, "Er ontbreekt een entiteit van de controller: de UVR regelt op de RAS."
            st = self.hass.states.get(ids[sleutel])
            if st is None or st.state == STATE_UNAVAILABLE:
                return WIE_WARMTEPOMP, "De controller is niet bereikbaar: na een kwartier regelt de UVR op de RAS."
        return WIE_HA, "Home Assistant stuurt de gewenste en gemeten temperatuur naar de UVR."

    def eid(self, ref: str | None) -> str | None:
        """De huidige entity-ID van een bewaarde verwijzing."""
        return naar_id(self.hass, ref)

    def gevolgde_entiteiten(self) -> list[str]:
        """Alles waarop het doel of de gegevens rusten (huidige entity-ID's)."""
        refs: list[str | None] = []
        for k in self.kamers:
            refs += [k.cfg.get(G_TEMP), k.cfg.get(G_VOCHT), k.cfg.get(G_SCHEMA)]
        refs += [self.cfg.get(K_VAKANTIE), self.cfg.get(K_KAMERREGELING)]
        refs += [self.cfg.get(K_GEWENST), self.cfg.get(K_KOELVRAAG)]
        refs += list(self.cfg.get(K_PERSONEN) or [])
        refs += list(self.cfg.get(K_BEWEGINGEN) or [])
        return sorted({e for e in (self.eid(r) for r in refs) if e})

    # ------------------------------------------------------------ luisteraars
    @callback
    def luister(self, functie: Callable[[], None]) -> Callable[[], None]:
        """Laat een entiteit weten dat er iets veranderd is."""
        self._luisteraars.append(functie)

        def weg() -> None:
            if functie in self._luisteraars:
                self._luisteraars.remove(functie)

        return weg

    @callback
    def _meld(self) -> None:
        for functie in list(self._luisteraars):
            functie()

    # ------------------------------------------------------------ rekenen
    @callback
    def bereken(self, nu: datetime | None = None) -> None:
        """Werk alle kamers bij: metingen, doel, reden en stand."""
        nu = nu or dt_util.utcnow()
        st = self.hass.states.get
        self.thuis = any(
            (s := st(p)) is not None and s.state == STATE_HOME
            for p in (self.eid(r) for r in self.cfg.get(K_PERSONEN) or []) if p
        )
        minuten = float(self.cfg.get(K_BEWEGING_MIN, STANDAARD_BEWEGING_MIN) or 0)
        self.beweging = False
        for b in self.cfg.get(K_BEWEGINGEN) or []:
            s = st(e) if (e := self.eid(b)) else None
            if s is None:
                continue
            if s.state == STATE_ON or (
                s.state == "off"
                and minuten > 0
                and (nu - s.last_changed).total_seconds() < minuten * 60
            ):
                self.beweging = True
        vak = self.eid(self.cfg.get(K_VAKANTIE))
        self.vakantie = bool(vak) and (s := st(vak)) is not None and s.state == STATE_ON
        kr = self.eid(self.cfg.get(K_KAMERREGELING))
        s = st(kr) if kr else None
        self.controller_tekst = (
            s.state if s is not None and s.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE) else None
        )
        for k in self.kamers:
            self._bereken_kamer(k, nu)
        w = self.woonkamer
        self.naar_uvr = bereken_naar_uvr(w) if w is not None else NaarUVR()
        self.uvr_nu = getal(self.hass, self.eid(self.cfg.get(K_GEWENST)))

    def _bereken_kamer(self, k: Kamer, nu: datetime) -> None:
        st = self.hass.states.get
        ts = st(e) if (e := self.eid(k.cfg.get(G_TEMP))) else None
        vs = st(e) if (e := self.eid(k.cfg.get(G_VOCHT))) else None
        k.temp = _getal(ts)
        k.vocht = _getal(vs)
        if k.vocht is not None and not 0 < k.vocht <= 100:
            k.vocht = None
        # Een Zigbee-sensor meldt alleen veranderingen. Is van temperatuur en
        # vocht samen al lang niets gehoord, dan is de sensor waarschijnlijk weg.
        tijden = [t for t in (_laatst(ts), _laatst(vs)) if t is not None]
        if tijden and nu - max(tijden) > SENSOR_OUD:
            k.temp = k.vocht = None
        k.dauwpunt = dauwpunt(k.temp, k.vocht)
        if not k.regelt:
            k.doel, k.reden, k.stand = None, "geen regeling", 0
            return
        if k.modus == MODUS_UIT:
            bodem = k.cfg.get(G_BODEM)
            k.doel = _begrens(float(bodem)) if bodem else None
            k.reden = "uit, de bodemtemperatuur wordt bewaakt"
            k.stand = 2
            return
        k.stand = 1
        koel = "koelen, " if k.modus == MODUS_KOELEN else ""
        if self.vakantie:
            k.doel = _begrens(float(self.cfg.get(K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP)))
            k.reden = koel + "vakantie"
            return
        if k.modus == MODUS_HANDMATIG and k.handmatig is not None:
            k.doel = _begrens(k.handmatig)
            k.reden = "handmatig"
            return
        comfort = float(k.cfg.get(G_COMFORT) or 20.0)
        laag = float(k.cfg.get(G_LAAG) or comfort)
        schema = k.cfg.get(G_SCHEMA)
        if schema:
            s = st(e) if (e := self.eid(schema)) else None
            if s is None or s.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                binnen, reden = True, "comfort (weekschema onbekend)"
            elif s.state == STATE_ON:
                binnen, reden = True, "comfort (weekschema)"
            else:
                binnen, reden = False, "laag (buiten het weekschema)"
        else:
            binnen, reden = True, "vaste temperatuur (geen weekschema)"
        reden = koel + reden
        if not binnen:
            k.doel, k.reden = _begrens(laag), reden
            return
        toeslag = float(k.cfg.get(G_TOESLAG) or 0.0)
        if toeslag > 0 and (self.thuis or self.beweging):
            k.doel = _begrens(comfort + toeslag)
            k.reden = reden + " met toeslag, " + ("iemand thuis" if self.thuis else "beweging")
            return
        k.doel, k.reden = _begrens(comfort), reden

    def gegevens(self) -> dict[str, list]:
        """De zes lijsten voor de actie kamers van de controller."""
        d: dict[str, list] = {
            "temp": [], "vocht": [], "doel": [], "stand": [],
            "bodem": [], "vocht_max": [], "naam": [],
        }
        for k in self.kamers:
            d["temp"].append(k.temp if k.temp is not None else -100.0)
            d["vocht"].append(k.vocht if k.vocht is not None else -1.0)
            d["doel"].append(k.doel if k.doel is not None and k.stand == 1 else 0.0)
            d["stand"].append(k.stand)
            bodem = k.cfg.get(G_BODEM) if k.regelt else None
            d["bodem"].append(float(bodem) if bodem else 0.0)
            grens = k.cfg.get(G_VOCHTGRENS) if k.regelt else None
            d["vocht_max"].append(float(grens) if grens else 0.0)
            d["naam"].append(k.naam[:20])
        return d

    # ------------------------------------------------------------ wijzigen
    @callback
    def zet_modus(self, nr: int, modus: str, handmatig: float | None = None) -> None:
        k = self.kamer(nr)
        k.modus = modus
        if handmatig is not None:
            k.handmatig = _begrens(handmatig)
        self.wijziging()

    @callback
    def zet_stand_woonkamer(self, stand: str) -> None:
        if stand in STANDEN and stand != self.stand_woonkamer:
            _LOGGER.info("Woonkamer: stand %s", stand)
            self.stand_woonkamer = stand
            self.sturen.gemeten_op = None
            self.wijziging()

    @callback
    def zet_instelling(self, nr: int | None, sleutel: str, waarde: Any) -> None:
        """Een instelling wijzigen vanaf het dashboard en bewaren (zonder herladen)."""
        if nr is None:
            self.cfg[sleutel] = waarde
        else:
            groepen = [dict(g) for g in (self.cfg.get(K_GROEPEN) or [])]
            while len(groepen) < GROEPEN:
                groepen.append({})
            groepen[nr - 1][sleutel] = waarde
            self.cfg[K_GROEPEN] = groepen
            self.kamer(nr).cfg[sleutel] = waarde
        if self.bewaar is not None:
            self.bewaar(self.cfg)
        self.bereken()
        self._meld()
        self.wijziging()

    async def async_zet_vakantie(self, aan: bool) -> None:
        """De schakelaar Vakantie van de controller (voor het hele huis)."""
        eid = self.eid(self.cfg.get(K_VAKANTIE))
        if eid:
            await self.hass.services.async_call(
                eid.split(".")[0], "turn_on" if aan else "turn_off", {"entity_id": eid}, blocking=True
            )

    @callback
    def zet_stand(self, stand: str) -> None:
        if stand in STANDEN and stand != self.stand:
            _LOGGER.info("Kamers: stand %s", stand)
            self.stand = stand
            self.wijziging()

    @callback
    def wijziging(self) -> None:
        """Er is iets veranderd: binnen enkele seconden opnieuw rekenen en sturen."""
        if not self._gestart or self._gepland is not None:
            return
        self._gepland = async_call_later(self.hass, STUUR_WACHT, self._gepland_uitvoeren)

    async def _gepland_uitvoeren(self, _nu: datetime) -> None:
        self._gepland = None
        await self.async_ververs()

    # ------------------------------------------------------------ starten
    @callback
    def _veranderd(self, event: Event) -> None:
        eid = event.data.get("entity_id")
        if eid == self.eid(self.cfg.get(K_KOELVRAAG)):
            self._koelvraag_gewijzigd(event)
        if eid == self.eid(self.cfg.get(K_VAKANTIE)):
            self._vakantie_gewijzigd(event)
        self.wijziging()

    @callback
    def _vakantie_gewijzigd(self, event: Event) -> None:
        """Vakantie aan of uit, waar dan ook: een melding."""
        oud, nieuw = event.data.get("old_state"), event.data.get("new_state")
        if oud is None or nieuw is None or oud.state not in ("on", "off") or nieuw.state not in ("on", "off"):
            return
        if oud.state == nieuw.state:
            return
        aan = nieuw.state == "on"
        temp = float(self.cfg.get(K_VAKANTIE_TEMP, STANDAARD_VAKANTIE_TEMP))
        if aan:
            tekst = (
                f"Vakantie staat aan: alle kamers die regelen krijgen {temp:.1f} °C. "
                "Terug van vakantie: kies bij één thermostaat de voorinstelling Geen, of een stand."
            ).replace(".0 °C", " °C").replace(".5 °C", ",5 °C")
        else:
            tekst = "Vakantie staat uit: alle kamers staan weer op hun eigen stand en temperatuur."
        if self.meldingen is not None:
            self.meldingen.vakantie(aan, tekst)

    @callback
    def _koelvraag_gewijzigd(self, event: Event) -> None:
        """Koelvraag ergens anders aan of uit gezet: de woonkamer volgt (bij Regelen)."""
        nieuw = event.data.get("new_state")
        w = self.woonkamer
        if self.stand_woonkamer != STAND_REGELEN or w is None or nieuw is None or nieuw.state not in ("on", "off"):
            return
        aan = nieuw.state == "on"
        if self.sturen.koel_gezet is not None and aan == self.sturen.koel_gezet:
            self.sturen.koel_gezet = None  # dat was de integratie zelf
            return
        if aan and w.modus != MODUS_KOELEN:
            w.modus = MODUS_KOELEN
        elif not aan and w.modus == MODUS_KOELEN:
            w.modus = MODUS_AUTO
        else:
            return
        _LOGGER.info("Woonkamer volgt de koelvraag van de controller: %s", w.modus)

    @callback
    def herabonneer(self) -> bool:
        """Na hernoemen opnieuw de juiste entiteiten volgen. True als er iets veranderde."""
        ids = self.gevolgde_entiteiten()
        if ids == self._gevolgd and (self._volg_weg is not None or not ids):
            return False
        if self._volg_weg is not None:
            self._volg_weg()
            self._volg_weg = None
        self._gevolgd = ids
        if ids:
            self._volg_weg = async_track_state_change_event(self.hass, ids, self._veranderd)
        self.wijziging()
        return True

    async def async_start(self) -> None:
        self._gestart = True
        self._start_op = dt_util.utcnow()
        self.herabonneer()
        self._weg.append(
            async_track_time_interval(
                self.hass, self._tik, STUUR_INTERVAL, name="warmtepomp kamers"
            )
        )
        self.bereken()
        # De thermostaten zetten eerst hun bewaarde stand terug; daarna sturen.
        self.wijziging()

    async def _tik(self, _nu: datetime) -> None:
        await self.async_ververs()

    @callback
    def async_stop(self) -> None:
        self._gestart = False
        if self._gepland is not None:
            self._gepland()
            self._gepland = None
        for weg in self._weg:
            weg()
        self._weg.clear()
        if self._volg_weg is not None:
            self._volg_weg()
            self._volg_weg = None
        self._gevolgd = []

    async def async_ververs(self) -> None:
        """Rekenen, de entiteiten bijwerken, de controller controleren en sturen."""
        self.bereken()
        self._meld()
        self._controleer_controller()
        self._controleer_woonkamer()
        if self.stand != STAND_UIT:
            await self.async_stuur()
        if self.stand_woonkamer == STAND_REGELEN and self.woonkamer is not None:
            await self.sturen.async_stuur(self.naar_uvr, self.controller_ids(), dt_util.utcnow(), GEMETEN_ELKE)
            self.uvr_nu = getal(self.hass, self.eid(self.cfg.get(K_GEWENST)))

    async def async_stuur(self) -> None:
        if not self.hass.services.has_service("esphome", self.dienst):
            self.fout = f"actie esphome.{self.dienst} niet gevonden"
            return
        data = self.gegevens()
        try:
            await self.hass.services.async_call("esphome", self.dienst, data, blocking=True)
        except Exception as err:  # noqa: BLE001 - de controller kan even weg zijn
            if self.fout is None:
                _LOGGER.warning("Kamers naar de controller sturen lukt niet: %s", err)
            self.fout = str(err)
            return
        if self.fout is not None:
            _LOGGER.info("Kamers gaan weer naar de controller")
        self.fout = None
        self.laatst_gestuurd = data
        self.laatst_gestuurd_op = dt_util.utcnow()

    # ------------------------------------------------------------ reparaties
    @callback
    def _controleer_controller(self) -> None:
        """Waarschuw als de controller en de stand van de integratie niet kloppen."""
        hass = self.hass
        gevonden = hass.services.has_service("esphome", self.dienst)
        self._issue(
            ISSUE_NIET_GEVONDEN,
            self.stand != STAND_UIT and not gevonden,
            {"actie": f"esphome.{self.dienst}"},
        )
        tekst = self.controller_tekst
        op_woonkamer = tekst is not None and tekst.strip().lower() == "woonkamer"
        per_kamer = tekst is not None and tekst.strip().lower().startswith("per kamer")
        self._issue(ISSUE_OP_WOONKAMER, self.stand == STAND_REGELEN and op_woonkamer, {})
        self._issue(
            ISSUE_REGELT_AL,
            self.stand in (STAND_MEEKIJKEN, STAND_UIT) and per_kamer,
            {"stand": self.stand.capitalize()},
        )

    @callback
    def _controleer_woonkamer(self) -> None:
        """Waarschuw als de oude automatiseringen en de stand Woonkamer niet kloppen."""
        if self._start_op is not None and dt_util.utcnow() - self._start_op < WACHT_NA_START:
            return  # automatiseringen zijn na een herstart misschien nog niet geladen
        oude = oude_automatiseringen(self.hass)
        regelen = self.stand_woonkamer == STAND_REGELEN
        aan = [naam for _eid, naam, is_aan, _bp in oude or [] if is_aan]
        self._issue(ISSUE_OUDE_AAN, regelen and bool(aan), {"automatiseringen": ", ".join(aan)})
        oude_woonkamer_aan = any(
            is_aan for _eid, _naam, is_aan, bp in oude or [] if bp == "warmtepomp_woonkamer.yaml"
        )
        ids = self.controller_ids()
        ontbreekt = [n for n, e in ids.items() if not e or self.hass.states.get(e) is None]
        onvolledig = regelen and (bool(ontbreekt) or self.woonkamer is None)
        self._issue(ISSUE_ONVOLLEDIG, onvolledig, {"ontbreekt": ", ".join(ontbreekt) or "de woonkamergroep regelt niet"})
        wie, uitleg = self.wie_regelt()
        self._issue(ISSUE_NIEMAND, oude is not None and wie == WIE_WARMTEPOMP and not onvolledig and not oude_woonkamer_aan,
                    {"stand": self.stand_woonkamer.capitalize(), "uitleg": uitleg})

    @callback
    def _issue(self, issue_id: str, actief: bool, plaats: dict[str, str]) -> None:
        if actief:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id,
                translation_placeholders=plaats or None,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    @callback
    def wis_issues(self) -> None:
        for issue_id in ALLE_ISSUES:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
