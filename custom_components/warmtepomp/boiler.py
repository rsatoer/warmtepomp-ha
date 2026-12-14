"""Boiler en energie (fase I3b, I3c): Home Assistant adviseert, de controller laadt.

Elke avond, een kwartier voor de avondcheck van de controller, maakt de
integratie het plan voor de nacht: in welk venster de controller laadt (het
daltarief, of bij een dynamisch contract het goedkoopste blok) en onder welke
grens ('s nachts laden onder 45 °C, of 40 °C als er morgen genoeg zon komt).
Uit de prijzen rekent hij ook de startgrens van het zonneladen voor morgen uit:
zon met een beetje bijhalen, of toch liever 's nachts. Na de avondcheck volgt
de melding boilerplan.

De controller doet het werk: zonneladen op de P1-meter (C11), de avondcheck en
het nachtladen. Home Assistant leert ervan: hoeveel minuten per graad de boiler
nodig heeft (de laatste 7 laadbeurten) en wat er misging (controle achteraf, met
leerpunten).

I3c: het nachtvenster is zo lang als nodig om tot ongeveer 48 °C te komen (29
minuten plus de geleerde minuten per graad); de UVR laadt door tot 52 °C als er
tijd over is. Eindigen twee nachtladingen op rij te laag, dan plant hij de
volgende tot 52 °C (bewaking: de boiler mag niet stelselmatig afkoelen). In het
weekend laadt hij op 12:20 één keer als de zon het niet deed.

Stand Uit: niets. Meekijken: rekenen en tonen, de oude automatisering zet de
controller. Regelen: de integratie zet de controller.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
import os
from statistics import median
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    WIE_CONTROLLER,
    WIE_HA,
    WIE_WARMTEPOMP,
    BEWAKING_AANTAL,
    BEWAKING_MARGE,
    BOILER_NODIG,
    BOILER_VOL,
    CONTRACT_DYNAMISCH,
    DALING_TOT_START,
    DOMAIN,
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
    K_DOEL_PLAN,
    K_GRENS_NORMAAL,
    K_GRENS_WACHT,
    K_MIN_STARTGRENS,
    K_NACHT_TOT,
    K_NACHT_VAN,
    K_NORDPOOL,
    K_NORDPOOL_GEBIED,
    K_OCHTEND_OM,
    K_OPSLAG,
    K_OPT_OPRUIM,
    K_PRIJS_DAL,
    K_PRIJS_NORMAAL,
    K_STAND_BOILER,
    K_TERUGLEVER,
    K_WEEKEND_OM,
    K_WEEKEND_OVERDAG,
    K_ZON_DREMPEL,
    K_ZON_MORGEN,
    LAAD_BASIS_MIN,
    LAADBEURTEN_LEREN,
    LAADLOGBOEK,
    LEERPUNTEN_DAGEN,
    OUDE_BLUEPRINTS,
    OUDE_BOILER,
    OUDE_MELDINGEN,
    PATROON_AANTAL,
    PATROON_DAGEN,
    SOORT_BOILER,
    SOORT_BOILERPLAN,
    STAND_MEEKIJKEN,
    STAND_REGELEN,
    STAND_UIT,
    STANDAARD_DAG_TOT,
    STANDAARD_DAG_VAN,
    STANDAARD_DAL_TOT,
    STANDAARD_DAL_VAN,
    STANDAARD_DOEL_PLAN,
    STANDAARD_GRENS_NORMAAL,
    STANDAARD_GRENS_WACHT,
    STANDAARD_LAAD_KW,
    STANDAARD_LAADDUUR,
    STANDAARD_MIN_PER_GRAAD,
    STANDAARD_MIN_STARTGRENS,
    STANDAARD_NACHT_TOT,
    STANDAARD_NACHT_VAN,
    STANDAARD_OCHTEND_OM,
    STANDAARD_WEEKEND_OM,
    STANDAARD_ZON_DREMPEL,
    STANDEN,
    ZON_FACTOR_MAX,
    ZON_FACTOR_STAP,
)
from .verwijzing import naar_id
from .woonkamer import oude_automatiseringen

if TYPE_CHECKING:
    from .kamers import KamerRegeling

_LOGGER = logging.getLogger(__name__)

WACHT_NA_START = timedelta(minutes=2)
VENSTER = timedelta(minutes=30)  # een taak mag tot zo lang na zijn tijd nog (na een herstart)
NEGATIEF_GRENS = 50.0  # bij een negatieve prijs laden tot bijna vol

ISSUE_OUDE_AAN = "boiler_oude_automatisering_aan"
ISSUE_NIEMAND = "boiler_niemand"
ISSUE_ONVOLLEDIG = "boiler_controller_onvolledig"
ISSUE_OPRUIMEN = "opruimen"
ALLE_ISSUES = (ISSUE_OUDE_AAN, ISSUE_NIEMAND, ISSUE_ONVOLLEDIG, ISSUE_OPRUIMEN)

PATROON_ADVIES = {
    "geen_lading": "Kijk op de controllerwebsite > Storingen en logboek > filter Boiler wat er 's nachts gebeurde, "
                   "en of Boiler regelen door ESP aan staat.",
    "te_kort": "De boiler wordt niet warm genoeg in de tijd die hij krijgt. Kijk of filter 2 schoon is en of de "
               "UVR de boiler tot de ingestelde temperatuur laadt.",
    "zon": "De zonverwachting is vaak te rooskleurig. Zet Genoeg zon vanaf hoger bij Configureren > Boiler: plan.",
    "schrijven": "De controller neemt het plan niet aan. Kijk of de controller bereikbaar is en of de "
                 "entiteiten bij Configureren > Boiler: controller kloppen.",
}


def _tijd(tekst: Any, standaard: str) -> time:
    for waarde in (tekst, standaard):
        try:
            delen = [int(d) for d in str(waarde).split(":")]
            return time(delen[0], delen[1] if len(delen) > 1 else 0)
        except (TypeError, ValueError, IndexError):
            continue
    return time(0, 0)


def _getal(state: State | None) -> float | None:
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


def _komma(waarde: float, decimalen: int = 1) -> str:
    tekst = f"{waarde:.{decimalen}f}"
    if decimalen and tekst.endswith("0"):
        tekst = tekst[: -decimalen - 1]
    return tekst.replace(".", ",")


def _uur(moment: datetime, omhoog: bool = False) -> float:
    """Tijdstip als uren voor de controller, op een kwartier (0 - 23,75)."""
    minuten = moment.hour * 60 + moment.minute + (1 if omhoog and moment.second else 0)
    kwartier = -(-minuten // 15) if omhoog else minuten // 15
    return (kwartier * 15 / 60) % 24


def _volgende(nu: datetime, t: time) -> datetime:
    """Het eerstvolgende moment (vanaf nu) met deze kloktijd."""
    moment = nu.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    return moment if moment > nu else moment + timedelta(days=1)


def startgrens_kw(dag: float, nacht: float, terug: float, laad_kw: float) -> float | None:
    """Vanaf hoeveel kW eigen zon is laden overdag goedkoper dan 's nachts?

    Een kWh laden overdag met een deel s eigen zon kost s * terug + (1 - s) * dag.
    's Nachts kost hij nacht. Overdag wint als s > (dag - nacht) / (dag - terug).
    """
    if dag - terug <= 0.001:
        return None
    deel = (dag - nacht) / (dag - terug)
    deel = min(max(deel, 0.2), 1.0)
    return round(min(max(deel * laad_kw, 0.5), 8.0), 1)


class BoilerPlan:
    """Rekent het plan uit, zet het op de controller en leert van wat er gebeurt."""

    def __init__(self, hass: HomeAssistant, regeling: KamerRegeling) -> None:
        self.hass = hass
        self.regeling = regeling
        self.cfg = regeling.cfg
        stand = self.cfg.get(K_STAND_BOILER, STAND_MEEKIJKEN)
        self.stand: str = stand if stand in STANDEN else STAND_MEEKIJKEN
        self.meldingen: Any = None  # door __init__ ingevuld
        self.plan: dict[str, Any] | None = None
        self.laadbeurten: list[dict[str, Any]] = []
        self.leerpunten: list[dict[str, Any]] = []
        self.zon_factor = 0.0
        self.zon_misser_op: str | None = None
        self.overdag_om: str | None = None
        self.overdag_reden = ""
        self.weekend_tekst = ""
        self._gedaan: dict[str, str] = {}
        self._laden_sinds: datetime | None = None
        self._s6_start: float | None = None
        self._luisteraars: list[Callable[[], None]] = []
        self._weg: list[Callable[[], None]] = []
        self._volg_weg: Callable[[], None] | None = None
        self._gevolgd: list[str] = []
        self._controle_weg: Callable[[], None] | None = None
        self._store: Store = Store(hass, 1, f"{DOMAIN}.boiler")
        self._start_op: datetime | None = None
        self._opruim: list[str] = []

    # ------------------------------------------------------------ instellingen
    def eid(self, sleutel: str) -> str | None:
        return naar_id(self.hass, self.cfg.get(sleutel))

    def _state(self, sleutel: str) -> State | None:
        eid = self.eid(sleutel)
        return self.hass.states.get(eid) if eid else None

    def waarde(self, sleutel: str) -> float | None:
        return _getal(self._state(sleutel))

    def _f(self, sleutel: str, standaard: float) -> float:
        try:
            return float(self.cfg.get(sleutel, standaard))
        except (TypeError, ValueError):
            return standaard

    def _prijs(self, sleutel: str) -> float | None:
        waarde = self.cfg.get(sleutel)
        try:
            return None if waarde in (None, "") else float(waarde)
        except (TypeError, ValueError):
            return None

    @property
    def regelen(self) -> bool:
        return self.stand == STAND_REGELEN

    @property
    def grens_normaal(self) -> float:
        return self._f(K_GRENS_NORMAAL, STANDAARD_GRENS_NORMAAL)

    @property
    def grens_wacht(self) -> float:
        return self._f(K_GRENS_WACHT, STANDAARD_GRENS_WACHT)

    @property
    def zon_drempel(self) -> float:
        """Genoeg zon vanaf, met wat hij geleerd heeft (zon viel tegen: hoger)."""
        return round(self._f(K_ZON_DREMPEL, STANDAARD_ZON_DREMPEL) * (1 + self.zon_factor), 1)

    @property
    def laad_kw(self) -> float:
        w = self.waarde(K_B_LAADVERMOGEN)
        return w / 1000 if w and 500 <= w <= 8000 else STANDAARD_LAAD_KW

    @property
    def doel_plan(self) -> float:
        return self._f(K_DOEL_PLAN, STANDAARD_DOEL_PLAN)

    def min_per_graad(self) -> float:
        """Minuten per graad erbij: de middelste van de laatste 7 laadbeurten die minstens 5 graden
        opwarmden (minuten min de 29 minuten opstart, gedeeld door de graden). Eerst 3,1."""
        monsters = []
        for b in self.laadbeurten:
            minuten, a, e = b.get("minuten"), b.get("s6_start"), b.get("s6_eind")
            if not minuten or a is None or e is None or minuten < 15 or e - a < 5:
                continue
            x = (minuten - LAAD_BASIS_MIN) / (e - a)
            if 1.0 <= x <= 8.0:
                monsters.append(x)
        monsters = monsters[-LAADBEURTEN_LEREN:]
        return round(median(monsters), 2) if len(monsters) >= 3 else STANDAARD_MIN_PER_GRAAD

    def laadduur(self, s6: float | None = None, doel: float | None = None) -> int:
        """Minuten om van S6 (min de daling tot het laden) tot het doel te komen; 70 als S6 onbekend is."""
        if s6 is None:
            return STANDAARD_LAADDUUR
        doel = self.doel_plan if doel is None else doel
        graden = max(doel - (s6 - DALING_TOT_START), 0.0)
        return int(round(min(max(LAAD_BASIS_MIN + self.min_per_graad() * graden, 30), 240)))

    def bewaking(self) -> bool:
        """Eindigden de laatste twee nachtladingen allebei te laag? Dan de volgende tot 52 °C."""
        nacht = [b for b in self.laadbeurten if b.get("waarom") == "nacht" and b.get("minuten", 0) >= 15
                 and b.get("s6_eind") is not None][-BEWAKING_AANTAL:]
        return len(nacht) == BEWAKING_AANTAL and all(b["s6_eind"] < self.doel_plan - BEWAKING_MARGE for b in nacht)

    def bezig(self) -> bool:
        s = self._state(K_B_WORDT_GELADEN)
        return s is not None and s.state == STATE_ON

    def wie_regelt(self) -> tuple[str, str]:
        """Wie regelt de boiler nu echt: Home Assistant, de controller of de UVR (tijdprogramma)."""
        s6 = self._state(K_B_S6)
        regie = self._state(K_B_REGIE)
        if s6 is None or s6.state == STATE_UNAVAILABLE or (regie is not None and regie.state == STATE_UNAVAILABLE):
            return WIE_WARMTEPOMP, "De controller is niet bereikbaar: de UVR laadt op zijn eigen tijdprogramma."
        if regie is not None and regie.state != STATE_ON:
            return WIE_WARMTEPOMP, ("Boiler regelen door ESP staat uit op de controller: de UVR laadt op zijn "
                                    "eigen tijdprogramma.")
        if not self.regelen:
            return WIE_CONTROLLER, (f"Boiler staat op {self.stand.capitalize()}: de controller laadt met zijn "
                                    "laatste instellingen.")
        ontbreekt = self.ontbreekt()
        if ontbreekt:
            return WIE_CONTROLLER, (f"Bij Boiler: controller ontbreekt {', '.join(ontbreekt)}: de controller laadt "
                                    "met zijn laatste instellingen.")
        return WIE_HA, "Home Assistant maakt elke avond het plan; de controller laadt."

    @callback
    def gevolgd_voor_wie(self) -> list[str]:
        return [e for e in (self.eid(K_B_S6), self.eid(K_B_REGIE)) if e]

    def ontbreekt(self) -> list[str]:
        return [k for k in BOILER_NODIG if not self.eid(k)]

    # ------------------------------------------------------------ luisteraars
    @callback
    def luister(self, functie: Callable[[], None]) -> Callable[[], None]:
        self._luisteraars.append(functie)

        def weg() -> None:
            if functie in self._luisteraars:
                self._luisteraars.remove(functie)

        return weg

    @callback
    def _meld(self) -> None:
        for functie in list(self._luisteraars):
            functie()

    @callback
    def zet_stand(self, stand: str) -> None:
        if stand in STANDEN and stand != self.stand:
            _LOGGER.info("Boiler: stand %s", stand)
            self.stand = stand
            self._meld()

    # ------------------------------------------------------------ starten
    async def async_start(self) -> None:
        self._start_op = dt_util.utcnow()
        try:
            data = await self._store.async_load() or {}
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Boiler: opgeslagen gegevens niet te lezen: %s", err)
            data = {}
        self.plan = data.get("plan") if isinstance(data.get("plan"), dict) else None
        self.laadbeurten = list(data.get("laadbeurten") or [])[-LAADLOGBOEK:]
        self.leerpunten = list(data.get("leerpunten") or [])
        self.zon_factor = float(data.get("zon_factor") or 0.0)
        self.zon_misser_op = data.get("zon_misser_op")
        self.overdag_om = data.get("overdag_om")
        self.weekend_tekst = str(data.get("weekend_tekst") or "")
        self._gedaan = dict(data.get("gedaan") or {})
        self.herabonneer()
        if self.bezig():
            self._laden_sinds, self._s6_start = dt_util.utcnow(), self.waarde(K_B_S6)
        self._weg.append(async_track_time_interval(self.hass, self._tik, timedelta(minutes=1), name="warmtepomp boiler"))
        if self.plan is None:
            await self.async_avondplan(schrijven=False)
        self._meld()

    @callback
    def async_stop(self) -> None:
        for weg in self._weg:
            weg()
        self._weg.clear()
        for weg in (self._volg_weg, self._controle_weg):
            if weg is not None:
                weg()
        self._volg_weg = self._controle_weg = None
        self._gevolgd = []

    def _opslag(self) -> dict[str, Any]:
        return {
            "plan": self.plan,
            "laadbeurten": self.laadbeurten[-LAADLOGBOEK:],
            "leerpunten": self.leerpunten,
            "zon_factor": self.zon_factor,
            "zon_misser_op": self.zon_misser_op,
            "overdag_om": self.overdag_om,
            "weekend_tekst": self.weekend_tekst,
            "gedaan": self._gedaan,
        }

    @callback
    def _bewaar(self) -> None:
        self._store.async_delay_save(self._opslag, 1)

    async def async_bewaar_nu(self) -> None:
        try:
            await self._store.async_save(self._opslag())
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Boiler bewaren lukt niet: %s", err)

    @callback
    def herabonneer(self) -> None:
        ids = [e for e in (self.eid(K_B_WORDT_GELADEN),) if e]
        if ids == self._gevolgd and (self._volg_weg is not None or not ids):
            return
        if self._volg_weg is not None:
            self._volg_weg()
            self._volg_weg = None
        self._gevolgd = ids
        if ids:
            self._volg_weg = async_track_state_change_event(self.hass, ids, self._laden_gewijzigd)

    # ------------------------------------------------------------ laadbeurten
    @callback
    def _laden_gewijzigd(self, event: Event) -> None:
        oud: State | None = event.data.get("old_state")
        nieuw: State | None = event.data.get("new_state")
        if nieuw is None:
            return
        if nieuw.state == STATE_ON and (oud is None or oud.state != STATE_ON):
            self._laden_sinds, self._s6_start = dt_util.utcnow(), self.waarde(K_B_S6)
        elif nieuw.state == "off" and oud is not None and oud.state == STATE_ON and self._laden_sinds is not None:
            self._laadbeurt_klaar()

    @callback
    def _laadbeurt_klaar(self) -> None:
        sinds = self._laden_sinds
        self._laden_sinds = None
        if sinds is None:
            return
        minuten = round((dt_util.utcnow() - sinds).total_seconds() / 60)
        s6 = self.waarde(K_B_S6)
        lokaal = dt_util.as_local(sinds)
        overdag = _tijd(self.cfg.get(K_DAG_VAN), STANDAARD_DAG_VAN) <= lokaal.time() < _tijd(
            self.cfg.get(K_DAG_TOT), STANDAARD_DAG_TOT)
        beurt = {
            "start": lokaal.isoformat(timespec="minutes"),
            "minuten": minuten,
            "s6_start": self._s6_start,
            "s6_eind": s6,
            "waarom": "overdag" if overdag else "nacht",
        }
        self.laadbeurten = (self.laadbeurten + [beurt])[-LAADLOGBOEK:]
        _LOGGER.info("Boiler geladen: %d min, %s tot %s °C", minuten, self._s6_start, s6)
        # Bewaking: één te korte nachtlading is niet erg (de volgende trekt hem bij), twee op rij wel.
        if not overdag and self.bewaking():
            ondergrens = self.doel_plan - BEWAKING_MARGE
            self._misser(
                "te_kort", "Warmtepomp: boiler twee keer te kort geladen",
                f"De laatste {BEWAKING_AANTAL} nachtladingen eindigden onder {_komma(ondergrens)} °C (nu {_komma(s6)} °C). "
                f"Wat ik nu doe: de volgende nachtlading plan ik tot {_komma(BOILER_VOL)} °C.",
                f"ik reken nu met {_komma(self.min_per_graad())} minuten per graad.",
            )
        self._bewaar()
        self._meld()

    # ------------------------------------------------------------ leren
    @callback
    def _misser(self, soort: str, titel: str, nu_tekst: str, leer_tekst: str) -> None:
        moment = dt_util.utcnow()
        grens = moment - timedelta(days=LEERPUNTEN_DAGEN)
        self.leerpunten = [lp for lp in self.leerpunten if dt_util.parse_datetime(lp["tijd"]) and
                           dt_util.parse_datetime(lp["tijd"]) >= grens]
        self.leerpunten.append({"tijd": moment.isoformat(), "soort": soort, "tekst": f"{titel}: {leer_tekst}"})
        self._melding(f"boiler_{soort}", SOORT_BOILER, titel, f"{nu_tekst} Wat ik leer: {leer_tekst}")
        week = moment - timedelta(days=PATROON_DAGEN)
        aantal = sum(1 for lp in self.leerpunten
                     if lp["soort"] == soort and dt_util.parse_datetime(lp["tijd"]) >= week)
        if aantal >= PATROON_AANTAL:
            self._melding(
                f"boiler_patroon_{soort}", SOORT_BOILER, "Warmtepomp: boiler, dit wordt een patroon",
                f"Dit is de {aantal}e keer in {PATROON_DAGEN} dagen: {titel.split(': ', 1)[-1].lower()}. "
                f"{PATROON_ADVIES.get(soort, '')}",
            )
        self._bewaar()
        self._meld()

    @callback
    def wis_leerpunten(self) -> None:
        self.leerpunten = []
        self.zon_factor = 0.0
        self.zon_misser_op = None
        self._bewaar()
        self._meld()

    @callback
    def _melding(self, sleutel: str, soort: str, titel: str, tekst: str) -> None:
        if self.meldingen is None or self.stand == STAND_UIT:
            return
        if self.stand == STAND_MEEKIJKEN:
            titel += " (meekijken)"
        self.meldingen.stuur(sleutel, soort, titel, tekst)

    # ------------------------------------------------------------ prijzen
    def _is_dal(self, moment: datetime) -> bool:
        if self.cfg.get(K_CONTRACT) == CONTRACT_DYNAMISCH or self._prijs(K_PRIJS_DAL) is None:
            return False
        if self.cfg.get(K_DAL_WEEKEND, True) and moment.isoweekday() in (6, 7):
            return True
        van = _tijd(self.cfg.get(K_DAL_VAN), STANDAARD_DAL_VAN)
        tot = _tijd(self.cfg.get(K_DAL_TOT), STANDAARD_DAL_TOT)
        t = moment.time()
        return van <= t < tot if van < tot else (t >= van or t < tot)

    async def _nordpool(self, dag: date) -> list[tuple[float, float, float]]:
        """(begin, eind, euro per kWh met opslag) voor een dag, of [] als het niet lukt."""
        entry = self.cfg.get(K_NORDPOOL)
        if not entry or not self.hass.services.has_service("nordpool", "get_prices_for_date"):
            return []
        gebied = str(self.cfg.get(K_NORDPOOL_GEBIED) or "NL")
        opslag = self._prijs(K_OPSLAG) or 0.0
        try:
            antwoord = await self.hass.services.async_call(
                "nordpool", "get_prices_for_date",
                {"config_entry": entry, "date": dag.isoformat(), "areas": [gebied], "currency": "EUR"},
                blocking=True, return_response=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Nord Pool-prijzen niet op te halen: %s", err)
            return []
        uit = []
        for s in (antwoord or {}).get(gebied, []) if isinstance(antwoord, dict) else []:
            begin, eind = dt_util.parse_datetime(str(s.get("start"))), dt_util.parse_datetime(str(s.get("end")))
            try:
                prijs = float(s.get("price")) / 1000 + opslag
            except (TypeError, ValueError):
                continue
            if begin and eind:
                uit.append((begin.timestamp(), eind.timestamp(), prijs))
        return uit

    @staticmethod
    def _goedkoopste(slots: list[tuple[float, float, float]], van: datetime, tot: datetime,
                     minuten: int) -> tuple[datetime, float] | None:
        """Het goedkoopste blok van zoveel minuten (per kwartier) binnen het venster."""
        n = max(1, -(-minuten // 15))
        start = van.timestamp() - van.timestamp() % 900 + (900 if van.timestamp() % 900 else 0)
        beste: tuple[float, float] | None = None
        while start + n * 900 <= tot.timestamp():
            prijzen = []
            for j in range(n):
                q = start + j * 900
                p = next((s[2] for s in slots if s[0] <= q < s[1]), None)
                if p is None:
                    break
                prijzen.append(p)
            if len(prijzen) == n:
                gem = sum(prijzen) / n
                if beste is None or gem < beste[1]:
                    beste = (start, gem)
            start += 900
        if beste is None:
            return None
        return dt_util.as_local(datetime.fromtimestamp(beste[0], tz=van.tzinfo)), beste[1]

    async def _startgrens(self, morgen: date, nacht_prijs: float | None) -> tuple[float | None, str]:
        """De startgrens van het zonneladen voor morgen, uit de prijzen. None: niets aanpassen."""
        terug = self._prijs(K_TERUGLEVER)
        if self.cfg.get(K_CONTRACT) == CONTRACT_DYNAMISCH:
            slots = await self._nordpool(morgen)
            van = datetime.combine(morgen, _tijd(self.cfg.get(K_DAG_VAN), STANDAARD_DAG_VAN), dt_util.DEFAULT_TIME_ZONE)
            tot = datetime.combine(morgen, _tijd(self.cfg.get(K_DAG_TOT), STANDAARD_DAG_TOT), dt_util.DEFAULT_TIME_ZONE)
            dag_prijzen = [s[2] for s in slots if van.timestamp() <= s[0] < tot.timestamp()]
            dag = sum(dag_prijzen) / len(dag_prijzen) if dag_prijzen else None
            nacht = nacht_prijs
        else:
            dag = self._prijs(K_PRIJS_NORMAAL)
            dal = self._prijs(K_PRIJS_DAL)
            nacht = dal if dal is not None else dag
            weekend = morgen.isoweekday() in (6, 7) and self.cfg.get(K_DAL_WEEKEND, True)
            if weekend and dal is not None:
                dag = dal
        if dag is None or nacht is None or terug is None:
            return None, "Zonneladen: de startgrens blijft zoals ingesteld (prijzen niet ingevuld)."
        kw = startgrens_kw(dag, nacht, terug, self.laad_kw)
        if kw is None:
            return None, "Zonneladen: de startgrens blijft zoals ingesteld."
        # Nooit op een beetje zon starten: dan betekent "te weinig zon" (afbreken en
        # afwachten in de controller) altijd iets.
        kw = max(kw, self._f(K_MIN_STARTGRENS, STANDAARD_MIN_STARTGRENS))
        return kw, (f"Zonneladen morgen vanaf {_komma(kw)} kW teruglevering: dan is laden op zon goedkoper "
                    f"dan 's nachts (dag € {_komma(dag, 3)}, nacht € {_komma(nacht, 3)}, terug € {_komma(terug, 3)} per kWh).")

    # ------------------------------------------------------------ het plan
    async def async_avondplan(self, schrijven: bool = True) -> None:
        nu = dt_util.as_local(dt_util.utcnow())
        s6 = self.waarde(K_B_S6)
        regie = self._state(K_B_REGIE)
        kwh_morgen = self.waarde(K_ZON_MORGEN)
        drempel = self.zon_drempel
        zon_ok = drempel > 0 and kwh_morgen is not None and kwh_morgen >= drempel
        morgen = (nu + timedelta(days=1)).date()
        weekend_morgen = bool(self.cfg.get(K_WEEKEND_OVERDAG)) and morgen.isoweekday() in (6, 7)
        wacht = (zon_ok or weekend_morgen) and s6 is not None and s6 >= self.grens_wacht
        grens = self.grens_wacht if wacht else self.grens_normaal
        # Het venster: vanaf Nacht: zoeken vanaf, of later als het daltarief later begint
        ws = _volgende(nu, _tijd(self.cfg.get(K_NACHT_VAN), STANDAARD_NACHT_VAN))
        dal_tekst = ""
        if self.cfg.get(K_CONTRACT) != CONTRACT_DYNAMISCH and self._prijs(K_PRIJS_DAL) is not None:
            d = _volgende(nu, _tijd(self.cfg.get(K_DAL_VAN), STANDAARD_DAL_VAN))
            if not self._is_dal(ws) and ws < d < ws + timedelta(hours=12):
                ws = d
            dal_tekst = " Daltarief."
        we = _volgende(ws, _tijd(self.cfg.get(K_NACHT_TOT), STANDAARD_NACHT_TOT))
        bewaking = self.bewaking()
        doel = BOILER_VOL if bewaking else self.doel_plan
        duur = self.laadduur(s6, doel)
        start, prijs_tekst, nacht_prijs = ws, dal_tekst, None
        if self.cfg.get(K_CONTRACT) == CONTRACT_DYNAMISCH:
            slots = await self._nordpool(ws.date())
            if we.date() != ws.date():
                slots += await self._nordpool(we.date())
            blok = self._goedkoopste(slots, ws, we, duur)
            if blok is not None:
                start, nacht_prijs = blok
                prijs_tekst = f" Goedkoopste blok: € {_komma(nacht_prijs, 3)} per kWh."
                if nacht_prijs < 0:
                    grens = max(grens, NEGATIEF_GRENS)
                    doel = BOILER_VOL
                    duur = self.laadduur(s6, doel)
                    prijs_tekst += " Negatieve prijs: extra laden."
            else:
                prijs_tekst = " Geen Nord Pool-prijzen: begin van het venster."
        elif self._prijs(K_PRIJS_DAL) is not None:
            nacht_prijs = self._prijs(K_PRIJS_DAL)
        eind = start + timedelta(minutes=duur)
        van_u, tot_u = _uur(start), _uur(eind, omhoog=True)
        nodig = s6 is None or s6 < grens
        if wacht and zon_ok:
            reden = f"Wacht op de zon: morgen {_komma(kwh_morgen)} kWh verwacht (genoeg vanaf {_komma(drempel)})."
        elif wacht:
            om_tekst = _tijd(self.cfg.get(K_WEEKEND_OM), STANDAARD_WEEKEND_OM).strftime("%H:%M")
            reden = f"Wacht op het weekend: morgen om {om_tekst} één keer laden als de zon het niet deed."
        elif zon_ok or weekend_morgen:
            reden = "Boiler te koud om op de zon te wachten."
        elif kwh_morgen is not None:
            reden = f"Morgen {_komma(kwh_morgen)} kWh zon verwacht."
        else:
            reden = ""
        s6_tekst = f"{_komma(s6)} °C" if s6 is not None else "onbekend"
        if regie is not None and regie.state == "off":
            kort, tekst = "Controller regelt de boiler niet", (
                "Boiler regelen door de controller staat uit: de UVR laadt op zijn eigen tijdprogramma.")
        elif nodig:
            kort = f"Vannacht {start:%H:%M}-{eind:%H:%M}"
            doel_tekst = (f" Bewaking: de laatste {BEWAKING_AANTAL} nachtladingen waren te kort, dus tot "
                          f"{_komma(doel)} °C ({duur} min)." if bewaking else f" {duur} min, tot ongeveer {_komma(doel)} °C.")
            tekst = (f"Vannacht {start:%H:%M}-{eind:%H:%M} laden als de boiler onder {_komma(grens)} °C is "
                     f"(nu {s6_tekst}).{doel_tekst}{prijs_tekst} {reden}").strip()
        else:
            kort = "Vannacht niet nodig"
            tekst = (f"Vannacht niet laden: de boiler is {s6_tekst}, de grens is {_komma(grens)} °C. "
                     f"De controller laadt alleen als hij bij de avondcheck onder de grens zit.{prijs_tekst} {reden}").strip()
        zon_kw, zon_tekst = await self._startgrens(morgen, nacht_prijs)
        self.plan = {
            "gemaakt": nu.isoformat(timespec="minutes"),
            "kort": kort,
            "tekst": tekst,
            "zon_tekst": zon_tekst,
            "grens": grens,
            "nacht_van": van_u,
            "nacht_tot": tot_u,
            "start": start.isoformat(timespec="minutes"),
            "eind": eind.isoformat(timespec="minutes"),
            "laadduur": duur,
            "doel": doel,
            "min_per_graad": self.min_per_graad(),
            "bewaking": bewaking,
            "nodig": nodig,
            "wacht": wacht,
            "wacht_zon": wacht and zon_ok,
            "kwh_morgen": kwh_morgen,
            "zon_drempel": drempel,
            "startgrens_zon": zon_kw,
            "s6": s6,
        }
        if schrijven and self.regelen:
            await self._schrijf({K_B_AVOND_GRENS: grens, K_B_NACHT_VAN: van_u, K_B_NACHT_TOT: tot_u})
        if self._controle_weg is not None:
            self._controle_weg()
            self._controle_weg = None
        if schrijven and nodig and self.regelen:  # alleen controleren wat echt op de controller staat
            wacht_s = max(60.0, (eind + timedelta(minutes=20) - nu).total_seconds())
            self._controle_weg = async_call_later(self.hass, wacht_s, self._controle_nacht)
        self._bewaar()
        self._meld()

    async def _schrijf(self, waarden: dict[str, float], opnieuw: bool = True) -> None:
        """Waarden op de controller zetten, en na 10 seconden kijken of hij ze heeft."""
        for sleutel, waarde in waarden.items():
            eid = self.eid(sleutel)
            if not eid:
                continue
            huidig = self.waarde(sleutel)
            if huidig is not None and abs(huidig - waarde) < 0.01:
                continue
            try:
                await self.hass.services.async_call("number", "set_value", {"entity_id": eid, "value": waarde},
                                                    blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Boiler: %s niet op de controller gezet: %s", eid, err)

        async def controleer(_nu: datetime) -> None:
            fout = {k: v for k, v in waarden.items()
                    if self.eid(k) and (self.waarde(k) is None or abs(self.waarde(k) - v) >= 0.01)}
            if not fout:
                return
            if opnieuw:
                await self._schrijf(fout, opnieuw=False)
                return
            self._misser(
                "schrijven", "Warmtepomp: boilerplan niet op de controller",
                "De controller nam het plan niet aan. Wat ik nu doe: de controller laadt met zijn vorige instellingen, "
                "de UVR blijft het vangnet.",
                "ik zet het plan voortaan nog een keer, 10 seconden later.",
            )

        async_call_later(self.hass, 10, controleer)

    def nu_op_de_controller(self) -> dict[str, float | None]:
        return {
            "grens": self.waarde(K_B_AVOND_GRENS),
            "nacht_van": self.waarde(K_B_NACHT_VAN),
            "nacht_tot": self.waarde(K_B_NACHT_TOT),
            "startgrens_zon": self.waarde(K_B_ZON_START),
        }

    def gelijk(self) -> bool | None:
        """Doet de controller wat het plan zegt? (Meekijken: zet de oude automatisering hetzelfde?)"""
        if self.plan is None:
            return None
        nu = self.nu_op_de_controller()
        if nu["grens"] is None or nu["nacht_van"] is None:
            return None
        return abs(nu["grens"] - self.plan["grens"]) < 0.01 and abs(nu["nacht_van"] - self.plan["nacht_van"]) < 0.01

    async def _melding_plan(self) -> None:
        if self.plan is None:
            return
        tekst = self.plan["tekst"]
        reden = self._state(K_B_REDEN)
        if reden is not None and reden.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
            tekst += f" Controller: {reden.state}."
        if self.stand == STAND_MEEKIJKEN:
            nu = self.nu_op_de_controller()
            g = self.gelijk()
            tekst += (f" Op de controller: grens {_komma(nu['grens']) if nu['grens'] is not None else '?'} °C, "
                      f"nachtladen vanaf {_komma(nu['nacht_van'], 2) if nu['nacht_van'] is not None else '?'} uur "
                      f"({'gelijk' if g else 'anders dan de integratie'}).")
        tekst += " " + self.plan.get("zon_tekst", "")
        self._melding("boilerplan", SOORT_BOILERPLAN, "Warmtepomp: boilerplan", tekst.strip())

    async def _controle_nacht(self, _nu: datetime) -> None:
        self._controle_weg = None
        plan = self.plan
        if plan is None or not plan.get("nodig") or not self.regelen:
            return  # alleen als het plan echt op de controller staat
        start = dt_util.parse_datetime(plan["start"])
        eind = dt_util.parse_datetime(plan["eind"])
        if start is None or eind is None or self.bezig():
            return
        geladen = any(
            (b_start := dt_util.parse_datetime(b["start"])) is not None
            and start - timedelta(minutes=30) <= b_start <= eind for b in self.laadbeurten
        )
        if geladen:
            return
        s6 = self.waarde(K_B_S6)
        if s6 is not None and s6 >= plan["grens"]:
            return  # toch warm genoeg (de controller laadt alleen onder de grens)
        self._misser(
            "geen_lading", "Warmtepomp: boiler vannacht niet geladen",
            f"Laden stond gepland van {start:%H:%M} tot {eind:%H:%M}, maar de boiler is niet geladen "
            f"(nu {_komma(s6) if s6 is not None else '?'} °C). Wat ik nu doe: de avondcheck probeert het vanavond opnieuw; "
            "de UVR laadt op zijn eigen klok als vangnet.",
            "ik houd bij of dit vaker gebeurt; bij drie keer in een week krijg je advies.",
        )

    async def _controle_dag(self, nu: datetime) -> None:
        """Na het overdag-venster: viel de zon tegen terwijl we erop wachtten?"""
        plan = self.plan
        vandaag = nu.date().isoformat()
        if self.regelen and plan is not None and plan.get("wacht_zon", plan.get("wacht")) \
                and plan.get("kwh_morgen") is not None \
                and str(plan.get("gemaakt", ""))[:10] == (nu.date() - timedelta(days=1)).isoformat():
            s6 = self.waarde(K_B_S6)
            dag_van = datetime.combine(nu.date(), _tijd(self.cfg.get(K_DAG_VAN), STANDAARD_DAG_VAN), nu.tzinfo)
            overdag = any((b := dt_util.parse_datetime(x["start"])) is not None and b >= dag_van - timedelta(hours=2)
                          for x in self.laadbeurten)
            if s6 is not None and s6 < self.grens_normaal - 1 and not overdag:
                oud = self.zon_drempel
                self.zon_factor = round(min(ZON_FACTOR_MAX, self.zon_factor + ZON_FACTOR_STAP), 2)
                self.zon_misser_op = vandaag
                self._misser(
                    "zon", "Warmtepomp: zon viel tegen",
                    f"Er was {_komma(plan['kwh_morgen'])} kWh zon verwacht, maar de boiler is niet op zon geladen "
                    f"(nu {_komma(s6)} °C). Wat ik nu doe: de avondcheck laadt hem vannacht.",
                    f"ik wacht voortaan pas op de zon vanaf {_komma(self.zon_drempel)} kWh (was {_komma(oud)}).",
                )
                return
        if self.zon_factor > 0 and self.zon_misser_op:
            try:
                dagen = (nu.date() - date.fromisoformat(self.zon_misser_op)).days
            except ValueError:
                dagen = 99
            if dagen >= 7:
                self.zon_factor = 0.0
                self.leerpunten.append({"tijd": dt_util.utcnow().isoformat(), "soort": "zon_terug",
                                        "tekst": "Een week zonder misser: genoeg zon vanaf weer normaal."})
                self._bewaar()
                self._meld()

    async def _ochtendplan(self, nu: datetime) -> None:
        """Een negatieve prijs overdag: de controller één keer laten laden (stroom van het net levert dan geld op).

        Overdag laadt de controller verder op zon, met afbreken en afwachten als de zon tegenvalt. Alleen in
        het weekend laadt de integratie op de weekendtijd één keer als de zon het niet deed (_weekend_laden).
        """
        self.overdag_om, self.overdag_reden = None, ""
        s6 = self.waarde(K_B_S6)
        duur = self.laadduur(s6, NEGATIEF_GRENS)
        dag_van = datetime.combine(nu.date(), _tijd(self.cfg.get(K_DAG_VAN), STANDAARD_DAG_VAN), nu.tzinfo)
        dag_tot = datetime.combine(nu.date(), _tijd(self.cfg.get(K_DAG_TOT), STANDAARD_DAG_TOT), nu.tzinfo)
        vroegste = max(dag_van, nu + timedelta(minutes=5))
        laatste = dag_tot - timedelta(minutes=duur)
        if laatste < vroegste or s6 is None:
            return
        if self.cfg.get(K_CONTRACT) == CONTRACT_DYNAMISCH:
            blok = self._goedkoopste(await self._nordpool(nu.date()), vroegste, dag_tot, duur)
            if blok is not None and blok[1] < 0 and s6 < NEGATIEF_GRENS:
                self.overdag_om = blok[0].isoformat()
                self.overdag_reden = f"negatieve prijs (€ {_komma(blok[1], 3)} per kWh)"
        self._bewaar()
        self._meld()

    async def _overdag_laden(self) -> None:
        self.overdag_om = None
        regie = self._state(K_B_REGIE)
        s6 = self.waarde(K_B_S6)
        knop = self.eid(K_B_EEN_KEER)
        if not self.regelen or not knop or self.bezig() or (regie is not None and regie.state != STATE_ON):
            return
        if s6 is None or s6 >= NEGATIEF_GRENS:
            return
        try:
            await self.hass.services.async_call("button", "press", {"entity_id": knop}, blocking=True)
            _LOGGER.info("Boiler: overdag één keer laden (%s)", self.overdag_reden)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Boiler: één keer laden lukt niet: %s", err)
        self._bewaar()
        self._meld()

    async def _weekend_laden(self, nu: datetime) -> None:
        """Weekend: deed de zon het niet (boiler onder de normale grens, laadt niet), dan één keer laden."""
        s6 = self.waarde(K_B_S6)
        regie = self._state(K_B_REGIE)
        knop = self.eid(K_B_EEN_KEER)
        if s6 is None or s6 >= self.grens_normaal:
            self.weekend_tekst = f"{nu:%H:%M} niet nodig: boiler {_komma(s6) if s6 is not None else '?'} °C."
        elif self.bezig():
            self.weekend_tekst = f"{nu:%H:%M} niet nodig: de boiler laadt al."
        elif not self.regelen:
            self.weekend_tekst = f"{nu:%H:%M} zou ik laden (boiler {_komma(s6)} °C); meekijken: Home Assistant laadt niet zelf."
        elif not knop or (regie is not None and regie.state != STATE_ON):
            self.weekend_tekst = f"{nu:%H:%M} niet geladen: de controller regelt de boiler niet."
        else:
            try:
                await self.hass.services.async_call("button", "press", {"entity_id": knop}, blocking=True)
                self.weekend_tekst = f"{nu:%H:%M} één keer laden: boiler was {_komma(s6)} °C."
                _LOGGER.info("Boiler: weekend, één keer laden (%s °C)", s6)
            except Exception as err:  # noqa: BLE001
                self.weekend_tekst = f"{nu:%H:%M} één keer laden lukte niet."
                _LOGGER.warning("Boiler: één keer laden lukt niet: %s", err)
        self._bewaar()
        self._meld()

    # ------------------------------------------------------------ elke minuut
    def _taak(self, naam: str, moment: datetime, nu: datetime) -> bool:
        """Is het tijd voor deze taak, en is hij vandaag nog niet gedaan?"""
        dag = moment.date().isoformat()
        if moment <= nu < moment + VENSTER and self._gedaan.get(naam) != dag:
            self._gedaan[naam] = dag
            return True
        return False

    async def _tik(self, _nu: datetime) -> None:
        nu = dt_util.as_local(dt_util.utcnow())
        if self.stand != STAND_UIT:
            avond_uur = self.waarde(K_B_AVOND_TIJD)
            avond_uur = 17.0 if avond_uur is None else avond_uur
            avond = nu.replace(hour=int(avond_uur) % 24, minute=int(round((avond_uur % 1) * 60)) % 60,
                               second=0, microsecond=0)

            def om(t: time) -> datetime:
                return nu.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)

            if self._taak("avond", avond - timedelta(minutes=15), nu):
                await self.async_avondplan()
            if self._taak("melding", avond + timedelta(minutes=5), nu):
                await self._melding_plan()
            if self._taak("reset", om(time(6, 0)), nu) and self.regelen:
                waarden = {K_B_AVOND_GRENS: self.grens_normaal}
                if self.plan and self.plan.get("startgrens_zon") is not None:
                    waarden[K_B_ZON_START] = self.plan["startgrens_zon"]
                await self._schrijf(waarden)
            if self._taak("ochtend", om(_tijd(self.cfg.get(K_OCHTEND_OM), STANDAARD_OCHTEND_OM)), nu):
                await self._ochtendplan(nu)
            if self.cfg.get(K_WEEKEND_OVERDAG) and nu.isoweekday() in (6, 7) and self._taak(
                    "weekend", om(_tijd(self.cfg.get(K_WEEKEND_OM), STANDAARD_WEEKEND_OM)), nu):
                await self._weekend_laden(nu)
            if self._taak("controle_dag", om(_tijd(self.cfg.get(K_DAG_TOT), STANDAARD_DAG_TOT)), nu):
                await self._controle_dag(nu)
            if self.overdag_om:
                moment = dt_util.parse_datetime(self.overdag_om)
                if moment is None or nu >= moment + VENSTER:
                    self.overdag_om = None
                elif nu >= moment:
                    await self._overdag_laden()
        if nu.minute % 15 == 0:
            await self._opruim_lijst()
        self._controleer()

    async def _opruim_lijst(self) -> None:
        """Opruimhulp: wat aan oude automatiseringen en packages weg kan (na de overstap)."""
        if not self.cfg.get(K_OPT_OPRUIM):
            self._opruim = []
            return
        woonkamer = getattr(self.regeling, "stand_woonkamer", None) == STAND_REGELEN
        meldingen = getattr(self.meldingen, "stand", None) == STAND_REGELEN
        klaar = {**dict.fromkeys(OUDE_BLUEPRINTS, woonkamer), **dict.fromkeys(OUDE_MELDINGEN, meldingen),
                 **dict.fromkeys(OUDE_BOILER, self.regelen)}
        lijst = []
        for _eid, naam, _aan, bp in oude_automatiseringen(self.hass, tuple(klaar)) or []:
            if klaar.get(bp):
                lijst.append(f"automatisering {naam}")
        pakketten = []
        if woonkamer:
            pakketten.append("warmtepomp_thermostaat.yaml")
        if self.regelen:
            pakketten += ["warmtepomp_boiler.yaml", "energiecontract.yaml"]
        for naam in pakketten:
            pad = self.hass.config.path("packages", naam)
            if await self.hass.async_add_executor_job(os.path.exists, pad):
                lijst.append(f"package packages/{naam}")
        self._opruim = lijst

    @callback
    def _controleer(self) -> None:
        if self._start_op is not None and dt_util.utcnow() - self._start_op < WACHT_NA_START:
            return
        oude = oude_automatiseringen(self.hass, OUDE_BOILER)
        aan = [naam for _eid, naam, is_aan, _bp in oude or [] if is_aan]
        self._issue(ISSUE_OUDE_AAN, self.regelen and bool(aan), {"automatiseringen": ", ".join(aan)})
        wie, uitleg = self.wie_regelt()
        tekst = {WIE_CONTROLLER: "de controller regelt de boiler",
                 WIE_WARMTEPOMP: "de warmtepomp regelt de boiler (tijdprogramma)"}.get(wie, "")
        self._issue(ISSUE_NIEMAND, oude is not None and wie != WIE_HA and not aan,
                    {"stand": self.stand.capitalize(), "wie": tekst, "uitleg": uitleg})
        ontbreekt = self.ontbreekt()
        self._issue(ISSUE_ONVOLLEDIG, self.stand != STAND_UIT and bool(ontbreekt), {"ontbreekt": ", ".join(ontbreekt)})
        self._issue(ISSUE_OPRUIMEN, bool(self._opruim), {"lijst": "; ".join(self._opruim)})

    @callback
    def _issue(self, issue_id: str, actief: bool, plaats: dict[str, str]) -> None:
        if actief:
            ir.async_create_issue(
                self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id, translation_placeholders=plaats or None,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
