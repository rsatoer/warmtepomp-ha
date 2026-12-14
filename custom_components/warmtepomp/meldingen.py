"""Meldingen (fase I3a): van de controller, de kamers en vakantie.

Een melding gaat naar je telefoon en het dashboard (een melding in Home
Assistant), en bij een storing ook naar de speakers. Een speaker spreekt pas
als er iemand bij is: bij beweging in die kamer, buiten de stille uren. Een
speaker zonder eigen bewegingssensor wacht op beweging ergens in huis. Is de
melding opgelost of bevestigd voordat iemand er is, dan zegt hij niets.

Stand Uit: geen meldingen. Meekijken: wat van de controller komt, staat alleen
in de sensor Meldingen: laatste; kamer-, vakantie- en boilermeldingen gaan wel
naar telefoon en dashboard. Regelen: alles.

Sinds 0.6.0 kies je personen in plaats van telefoons: een melding gaat naar elk
apparaat met de Home Assistant-app van die persoon (behalve wat bij "Niet naar
deze apparaten" staat). Een nieuwe telefoon gaat zo vanzelf mee.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, time, timedelta
import logging
import re
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

from .const import (
    BATTERIJ_TERUG,
    DOMAIN,
    G_TEMP,
    G_VOCHTGRENS,
    K_BATTERIJ_GRENS,
    K_BEVESTIGEN,
    K_BEWEGINGEN,
    K_CONTROLLER_MELDING,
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
    K_STAND_MELDINGEN,
    K_STIL_TOT,
    K_STIL_VAN,
    K_TAAL,
    K_TELEFOON_2_SOORTEN,
    K_TELEFOON_SOORTEN,
    K_TTS,
    MODUS_KOELEN,
    MODUS_UIT,
    OUDE_MELDINGEN,
    SENSOR_WEG_NA,
    SOORT_BOILERPLAN,
    SOORT_CONTROLLER,
    SOORT_KAMER_KOUD,
    SOORT_KAMER_SENSOR,
    SOORT_KAMER_VOCHT,
    SOORT_TEST,
    SOORT_VAKANTIE,
    SOORTEN,
    SPEAKERS,
    STAND_MEEKIJKEN,
    STAND_REGELEN,
    STAND_UIT,
    STANDAARD_BATTERIJ_GRENS,
    STANDAARD_OFFLINE_MIN,
    STANDAARD_SOORTEN,
    STANDAARD_STIL_TOT,
    STANDAARD_STIL_VAN,
    STANDAARD_TAAL,
    STANDEN,
    TE_KOUD_DUUR,
    TE_KOUD_MARGE,
    TE_KOUD_TERUG,
    VOCHT_DUUR,
    VOCHT_TERUG,
    k_speaker,
    k_speaker_beweging,
)
from .verwijzing import naar_id
from .woonkamer import oude_automatiseringen

if TYPE_CHECKING:
    from .kamers import Kamer, KamerRegeling

_LOGGER = logging.getLogger(__name__)

WACHT_NA_START = timedelta(minutes=2)
OPSLAG_VERSIE = 1

NIVEAU_STORING = "storing"
NIVEAU_WAARSCHUWING = "waarschuwing"
NIVEAU_DASHBOARD = "dashboard"  # alleen in Home Assistant, niet naar de telefoon
NIVEAU_INFO = "info"
NIVEAU_OPGELOST = "opgelost"

ISSUE_OUDE_AAN = "meldingen_oude_automatisering_aan"
ISSUE_NIEMAND = "meldingen_niemand"
ISSUE_TELEFOON = "meldingen_telefoon_onbekend"
ISSUE_TELEFOON_2 = "meldingen_telefoon_2_onbekend"
ISSUE_PERSOON = "meldingen_persoon_geen_app"
ISSUE_PERSOON_2 = "meldingen_persoon_2_geen_app"
ALLE_ISSUES = (ISSUE_OUDE_AAN, ISSUE_NIEMAND, ISSUE_TELEFOON, ISSUE_TELEFOON_2, ISSUE_PERSOON, ISSUE_PERSOON_2)


def apparaten_van(hass: HomeAssistant, persoon: str | None) -> list[tuple[str, str]]:
    """(meldingsdienst, naam) van elk apparaat met de Home Assistant-app dat bij deze persoon hoort.

    Via de apparaten die de persoon volgt (device_trackers): een tracker van mobile_app
    hoort bij een registratie van de app; de meldingsdienst is mobile_app_ plus de naam
    van het apparaat, zoals de app hem aanmeldde.
    """
    st = hass.states.get(persoon) if persoon else None
    if st is None:
        return []
    reg = er.async_get(hass)
    uit: list[tuple[str, str]] = []
    for tracker in st.attributes.get("device_trackers") or []:
        item = reg.async_get(tracker)
        if item is None or item.platform != "mobile_app":
            continue
        naam = None
        ce_id = getattr(item, "config_entry_id", None)
        ce = hass.config_entries.async_get_entry(ce_id) if ce_id else None
        if ce is not None:
            naam = ce.data.get("device_name")
        if not naam and item.device_id:
            toestel = dr.async_get(hass).async_get(item.device_id)
            naam = (getattr(toestel, "name", None) if toestel else None)
        if not naam:
            continue
        paar = (f"mobile_app_{slugify(naam)}", str(naam))
        if paar not in uit:
            uit.append(paar)
    return uit


def persoon_van_dienst(hass: HomeAssistant, dienst: str | None) -> str | None:
    """De persoon bij wie deze telefoon hoort (voor de overstap van telefoons naar personen)."""
    dienst = str(dienst or "").strip().removeprefix("notify.")
    if not dienst:
        return None
    for st in sorted(hass.states.async_all("person"), key=lambda s: s.entity_id):
        if any(d == dienst for d, _n in apparaten_van(hass, st.entity_id)):
            return st.entity_id
    return None

# --------------------------------------------------------------- de controller
# Dezelfde teksten als de oude blueprint "Warmtepomp: meldingen".
NEGEER = {"Geen", STATE_UNAVAILABLE, STATE_UNKNOWN, "", "Home Assistant weggevallen"}
STORINGEN = {
    "Hoge druk",
    "Lage druk",
    "Temperatuurverschil secundair te hoog",
    "Aanvoer secundair te hoog",
    "Retour secundair te hoog",
    "Temperatuurverschil primair te groot",
    "Primaire uitgang te laag",
    "Temperatuurverschil bij koelen te hoog",
    "Secundaire uitgang bij koelen te laag",
}
ADVIES = {
    "Hoge druk": "Controleer de doorstroming van de afgifte: kraan dicht, filter 2 vuil, lucht of de cv-pomp. Lees de druk van de afgifte af.",
    "Lage druk": "Controleer de doorstroming van de bron: filter 1 vuil, lucht, de bronpomp of een kraan dicht. Of de bron is te koud.",
    "Temperatuurverschil secundair te hoog": "Te weinig doorstroming in de afgifte: filter 2, lucht, de cv-pomp of groepen dicht.",
    "Aanvoer secundair te hoog": "Te weinig doorstroming in de afgifte, of een te hoge gewenste temperatuur.",
    "Retour secundair te hoog": "Te weinig doorstroming in de afgifte, of een te hoge gewenste temperatuur.",
    "Temperatuurverschil primair te groot": "Te weinig doorstroming in de bron: filter 1, lucht of de bronpomp.",
    "Primaire uitgang te laag": "Bron te koud of te weinig doorstroming; kans op bevriezing. Laat de glycol controleren.",
    "Temperatuurverschil bij koelen te hoog": "Te weinig doorstroming tijdens het koelen.",
    "Secundaire uitgang bij koelen te laag": "Kans op bevriezing van de warmtewisselaar. Controleer de doorstroming en de koelwens.",
    "C.M.I. onbereikbaar": "De controller hoort de C.M.I. niet meer. Controleer of de C.M.I. aan staat en verbonden is met het netwerk.",
    "Onderhoud te laat": "Het jaarlijkse onderhoud is over tijd. Plan het in en klik daarna op Onderhoud gedaan op de controller-pagina.",
    "P1-meter onbereikbaar": "De controller krijgt geen gegevens van de P1-meter. Zonneladen zonder Home Assistant werkt dan niet.",
    "Filter 1 schoonmaken": "Onderhoudstaak: de doorstroming van de bron is te laag (het verschil S2 - S1 is te groot). Maak filter 1 schoon met de klus op de controller-pagina; daarna verdwijnt deze melding.",
    "Filter 2 schoonmaken": "Onderhoudstaak: de doorstroming van de afgifte is te laag (het verschil S4 - S3 is te groot). Maak filter 2 schoon met de klus op de controller-pagina; daarna verdwijnt deze melding.",
}
FILTERTAKEN = {"Filter 1 schoonmaken", "Filter 2 schoonmaken"}
# Deze kamermeldingen van de controller (bij Regeling Per kamer) doet de
# integratie zelf, met meer gegevens (batterij, namen). Niet dubbel melden.
EIGEN_KAMERTEKSTEN = ("Kamersensor weg", "Luchtvochtigheid te hoog")
KLEP = "Klep reageert niet"


@dataclass
class Melding:
    """Eén melding. sleutel: wat bij elkaar hoort (nieuw en opgelost)."""

    sleutel: str
    soort: str
    niveau: str
    titel: str
    tekst: str
    spreek: bool = False
    naam: str = ""  # de tekst van de controller (om hem terug te herkennen)
    via_controller: bool = False  # verstuurt de oude automatisering hem ook?
    kind: str = ""  # kamermeldingen: weg, batterij, vocht, koud
    namen: str = ""  # kamermeldingen: de kamers


def controller_melding(naam: str) -> Melding | None:
    """Een nieuwe tekst van de controller als melding (None: niet melden)."""
    if naam in NEGEER or naam.startswith(EIGEN_KAMERTEKSTEN):
        return None
    if naam.startswith(KLEP):
        kamers = naam.split(":", 1)[1].strip() if ":" in naam else "een kamer"
        return Melding(
            "klep", SOORT_KAMER_SENSOR, NIVEAU_WAARSCHUWING, "Warmtepomp: klep reageert niet",
            f"{kamers}: de kamer wordt niet warmer terwijl de klep open hoort te staan. "
            "Controleer de stelmotor op de verdeler en of de groep doorstroomt.",
            naam=naam, via_controller=True,
        )
    if naam in STORINGEN:
        niveau, titel = NIVEAU_STORING, "Storing warmtepomp: " + naam
    elif naam in FILTERTAKEN:
        niveau, titel = NIVEAU_WAARSCHUWING, "Onderhoudstaak warmtepomp: " + naam
    elif naam == "P1-meter onbereikbaar":
        niveau, titel = NIVEAU_DASHBOARD, "Warmtepomp: " + naam
    else:
        niveau, titel = NIVEAU_WAARSCHUWING, "Warmtepomp: " + naam
    return Melding(
        "controller", SOORT_CONTROLLER, niveau, titel,
        ADVIES.get(naam, "Kijk op de controller-pagina voor meer informatie."),
        spreek=niveau == NIVEAU_STORING or naam == "C.M.I. onbereikbaar",
        naam=naam, via_controller=True,
    )


def controller_opgelost(naam: str) -> Melding | None:
    """De tekst van de controller is weg (terug naar Geen)."""
    if naam in NEGEER or naam.startswith(EIGEN_KAMERTEKSTEN):
        return None
    if naam.startswith(KLEP):
        return Melding("klep", SOORT_KAMER_SENSOR, NIVEAU_OPGELOST, "Warmtepomp: klep weer goed",
                       "De kamer wordt weer warmer.", via_controller=True)
    return Melding("controller", SOORT_CONTROLLER, NIVEAU_OPGELOST, "Warmtepomp: opgelost",
                   f"{naam} is weg.", via_controller=True)


# --------------------------------------------------------------- hulpjes
def _namen(namen: list[str]) -> str:
    """Badkamer / Woonkamer en Keuken / A, B en C."""
    namen = list(dict.fromkeys(namen))
    if len(namen) <= 1:
        return namen[0] if namen else ""
    return ", ".join(namen[:-1]) + " en " + namen[-1]


def _komma(waarde: float, decimalen: int = 1) -> str:
    tekst = f"{waarde:.{decimalen}f}"
    if decimalen and tekst.endswith("0"):
        tekst = tekst[: -decimalen - 1]
    return tekst.replace(".", ",")


def _tijd(tekst: Any) -> time | None:
    try:
        delen = [int(d) for d in str(tekst).split(":")]
        return time(delen[0], delen[1] if len(delen) > 1 else 0)
    except (TypeError, ValueError, IndexError):
        return None


def _getal(state: State | None) -> float | None:
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


def batterij_bij(hass: HomeAssistant, sensor_id: str) -> str | None:
    """De batterijsensor van hetzelfde apparaat als de klimaatsensor."""
    reg = er.async_get(hass)
    e = reg.async_get(sensor_id)
    if e is not None and getattr(e, "device_id", None):
        for x in er.async_entries_for_device(reg, e.device_id):
            if x.entity_id == sensor_id or not x.entity_id.startswith("sensor."):
                continue
            s = hass.states.get(x.entity_id)
            if s is not None and s.attributes.get("device_class") == "battery":
                return x.entity_id
    # Zonder apparaat: dezelfde naam met _battery (Zigbee2MQTT)
    for eind in ("_temperature", "_temperatuur"):
        if sensor_id.endswith(eind):
            basis = sensor_id[: -len(eind)]
            for b in ("_battery", "_batterij"):
                if hass.states.get(basis + b) is not None:
                    return basis + b
    return None


def _slug(tekst: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", tekst.lower()).strip("_")


# --------------------------------------------------------------- meldingen
class Meldingen:
    """Volgt de controller en de kamers en verstuurt de meldingen."""

    def __init__(self, hass: HomeAssistant, regeling: KamerRegeling) -> None:
        self.hass = hass
        self.regeling = regeling
        self.cfg = regeling.cfg
        stand = self.cfg.get(K_STAND_MELDINGEN, STAND_MEEKIJKEN)
        self.stand: str = stand if stand in STANDEN else STAND_MEEKIJKEN
        self.laatste: dict[str, Any] | None = None
        self.wachtrij: list[dict[str, Any]] = []
        self._kamer_actief: dict[str, Melding] = {}
        self._sinds: dict[str, datetime] = {}
        self._controller_laatst: str | None = None  # laatste echte tekst van de controller
        self._offline_sinds: datetime | None = None
        self._offline_gemeld = False
        self._offline_gepland: Callable[[], None] | None = None
        self._batterijen: dict[str, str | None] = {}
        self._luisteraars: list[Callable[[], None]] = []
        self._weg: list[Callable[[], None]] = []
        self._volg_weg: Callable[[], None] | None = None
        self._gevolgd: list[str] = []
        self._store: Store = Store(hass, OPSLAG_VERSIE, f"{DOMAIN}.meldingen")
        self._slot = asyncio.Lock()
        self._telefoon_gewaarschuwd: set[str] = set()
        self._gestart = False
        self._start_op: datetime | None = None

    # ------------------------------------------------------------ instellingen
    def eid(self, ref: str | None) -> str | None:
        return naar_id(self.hass, ref)

    @property
    def soorten(self) -> set[str]:
        soorten = self.cfg.get(K_SOORTEN)
        return set(STANDAARD_SOORTEN if soorten is None else soorten) & set(SOORTEN)

    @staticmethod
    def _dienst(waarde: Any) -> str:
        return str(waarde or "").strip().removeprefix("notify.")

    @property
    def telefoon(self) -> str:
        """Telefoon 1."""
        return self._dienst(self.cfg.get(K_MELDING))

    @property
    def niet_naar(self) -> set[str]:
        return {self._dienst(d) for d in self.cfg.get(K_NIET_NAAR) or []}

    def telefoons(self) -> list[tuple[int, str, list[str], set[str]]]:
        """(nummer, naam, meldingsdiensten, welke soorten erheen gaan) voor ontvanger 1 en 2.

        Met een persoon: alle apparaten met de app van die persoon, behalve Niet naar.
        Zonder persoon: de oude telefoon (van voor 0.6.0)."""
        uit = []
        for nr, persoon_k, sleutel, soorten in ((1, K_PERSOON_1, K_MELDING, K_TELEFOON_SOORTEN),
                                                (2, K_PERSOON_2, K_MELDING_2, K_TELEFOON_2_SOORTEN)):
            lijst = self.cfg.get(soorten)
            wil = set(SOORTEN if lijst is None else lijst)
            persoon = self.eid(self.cfg.get(persoon_k))
            if persoon:
                st = self.hass.states.get(persoon)
                naam = (st.attributes.get("friendly_name") if st else None) or persoon.split(".", 1)[1]
                diensten = [d for d, _n in apparaten_van(self.hass, persoon) if d not in self.niet_naar]
                uit.append((nr, str(naam), diensten, wil))
                continue
            dienst = self._dienst(self.cfg.get(sleutel))
            if dienst:
                uit.append((nr, f"telefoon {nr}", [dienst], wil))
        return uit

    @property
    def batterij_grens(self) -> float:
        return float(self.cfg.get(K_BATTERIJ_GRENS, STANDAARD_BATTERIJ_GRENS) or STANDAARD_BATTERIJ_GRENS)

    @property
    def offline_minuten(self) -> float:
        return float(self.cfg.get(K_OFFLINE_MIN, STANDAARD_OFFLINE_MIN) or STANDAARD_OFFLINE_MIN)

    def speaker_slots(self) -> dict[int, tuple[str, str | None]]:
        """Per plek (1-4): de speaker en zijn eigen bewegingssensor (of None)."""
        uit = {}
        for n in range(1, SPEAKERS + 1):
            speaker = self.eid(self.cfg.get(k_speaker(n)))
            if speaker:
                uit[n] = (speaker, self.eid(self.cfg.get(k_speaker_beweging(n))))
        return uit

    def _alle_bewegingen(self) -> list[str]:
        refs = list(self.cfg.get(K_BEWEGINGEN) or [])
        refs += [self.cfg.get(k_speaker_beweging(n)) for n in range(1, SPEAKERS + 1)]
        return sorted({e for e in (self.eid(r) for r in refs) if e})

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

    # ------------------------------------------------------------ starten
    async def async_start(self) -> None:
        self._gestart = True
        self._start_op = dt_util.utcnow()
        try:
            opgeslagen = await self._store.async_load()
        except Exception as err:  # noqa: BLE001 - een kapot bestand mag de start niet stoppen
            _LOGGER.warning("Meldingen: opgeslagen gegevens niet te lezen: %s", err)
            opgeslagen = None
        self._herstel(opgeslagen or {})
        nu_tekst = self._state(K_CONTROLLER_MELDING)
        if nu_tekst is not None and nu_tekst.state not in NEGEER:
            self._controller_laatst = nu_tekst.state
        elif nu_tekst is not None and nu_tekst.state == "Geen":
            self._controller_laatst = None
        self.herabonneer()
        self._weg.append(
            async_track_time_interval(self.hass, self._tik, timedelta(minutes=1), name="warmtepomp meldingen")
        )
        self._weg.append(self.regeling.luister(self._kamers_bijgewerkt))
        actief = self._state(K_MELDING_ACTIEF)
        if actief is not None and actief.state == STATE_UNAVAILABLE:
            self._offline_begint()
        self._meld()

    @callback
    def async_stop(self) -> None:
        self._gestart = False
        for weg in self._weg:
            weg()
        self._weg.clear()
        if self._volg_weg is not None:
            self._volg_weg()
            self._volg_weg = None
        self._gevolgd = []
        if self._offline_gepland is not None:
            self._offline_gepland()
            self._offline_gepland = None

    def _herstel(self, data: dict[str, Any]) -> None:
        self.wachtrij = [
            w for w in data.get("wachtrij") or []
            if isinstance(w, dict) and w.get("speakers") and w.get("sleutel")
        ]
        oud = dt_util.utcnow() - timedelta(days=1)
        for sleutel, d in (data.get("actief") or {}).items():
            try:
                m = Melding(**d)
            except TypeError:
                continue
            self._kamer_actief[sleutel] = m
            self._sinds[sleutel] = oud  # meteen weer actief als het nog zo is: niet opnieuw melden
        self.laatste = data.get("laatste") if isinstance(data.get("laatste"), dict) else None
        if data.get("controller"):
            self._controller_laatst = str(data["controller"])

    def _opslag(self) -> dict[str, Any]:
        return {
            "wachtrij": self.wachtrij,
            "actief": {s: asdict(m) for s, m in self._kamer_actief.items()},
            "laatste": self.laatste,
            "controller": self._controller_laatst,
        }

    @callback
    def _bewaar(self) -> None:
        self._store.async_delay_save(self._opslag, 1)

    async def async_bewaar_nu(self) -> None:
        """Voor herladen: meteen bewaren, zodat de nieuwe start de wachtrij terugvindt."""
        try:
            await self._store.async_save(self._opslag())
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Meldingen bewaren lukt niet: %s", err)

    @callback
    def herabonneer(self) -> None:
        """De controller en de bewegingssensoren volgen (ook na hernoemen)."""
        refs = [self.cfg.get(K_CONTROLLER_MELDING), self.cfg.get(K_MELDING_ACTIEF), self.cfg.get(K_BEVESTIGEN)]
        ids = sorted({e for e in (self.eid(r) for r in refs) if e} | set(self._alle_bewegingen()))
        self._batterijen.clear()
        if ids == self._gevolgd and (self._volg_weg is not None or not ids):
            return
        if self._volg_weg is not None:
            self._volg_weg()
            self._volg_weg = None
        self._gevolgd = ids
        if ids:
            self._volg_weg = async_track_state_change_event(self.hass, ids, self._veranderd)

    def _state(self, sleutel: str) -> State | None:
        eid = self.eid(self.cfg.get(sleutel))
        return self.hass.states.get(eid) if eid else None

    # ------------------------------------------------------------ gebeurtenissen
    @callback
    def _veranderd(self, event: Event) -> None:
        eid = event.data.get("entity_id")
        oud: State | None = event.data.get("old_state")
        nieuw: State | None = event.data.get("new_state")
        if eid == self.eid(self.cfg.get(K_CONTROLLER_MELDING)):
            self._controller_tekst(oud, nieuw)
        if eid == self.eid(self.cfg.get(K_MELDING_ACTIEF)):
            self._actief_gewijzigd(oud, nieuw)
        if eid == self.eid(self.cfg.get(K_BEVESTIGEN)):
            if (
                oud is not None and nieuw is not None and oud.state != nieuw.state
                and oud.state != STATE_UNAVAILABLE and nieuw.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
            ):
                self.wis_wachtrij()  # de knop is ingedrukt
        if eid in self._alle_bewegingen() and nieuw is not None and nieuw.state == STATE_ON and self.wachtrij:
            self.hass.async_create_task(self.async_spreek_wachtrij())

    @callback
    def _controller_tekst(self, oud: State | None, nieuw: State | None) -> None:
        """Zoals de oude blueprint: een nieuwe tekst is een melding, terug naar Geen is opgelost."""
        if nieuw is None:
            return
        tekst = nieuw.state
        if tekst not in NEGEER:
            if tekst != self._controller_laatst:  # niet opnieuw na een korte onderbreking
                self._controller_laatst = tekst
                self._bewaar()
                m = controller_melding(tekst)
                if m is not None:
                    self._nieuw(m)
        elif tekst == "Geen":
            vorige = self._controller_laatst
            self._controller_laatst = None
            self._bewaar()
            if vorige is not None:
                m = controller_opgelost(vorige)
                if m is not None:
                    self._nieuw(m)
        if self.wachtrij:
            self._ruim_op()

    @callback
    def _actief_gewijzigd(self, oud: State | None, nieuw: State | None) -> None:
        """Melding actief onbereikbaar: de controller is offline."""
        if nieuw is None:
            return
        if nieuw.state == STATE_UNAVAILABLE and (oud is None or oud.state != STATE_UNAVAILABLE):
            self._offline_begint()
        elif nieuw.state != STATE_UNAVAILABLE and oud is not None and oud.state == STATE_UNAVAILABLE:
            if self._offline_gepland is not None:
                self._offline_gepland()
                self._offline_gepland = None
            if self._offline_gemeld:
                minuten = round((dt_util.utcnow() - (self._offline_sinds or dt_util.utcnow())).total_seconds() / 60)
                self._nieuw(Melding("offline", SOORT_CONTROLLER, NIVEAU_OPGELOST, "Warmtepomp: controller weer online",
                                    f"De controller is terug na {minuten} minuten.", via_controller=True))
            self._offline_gemeld = False
            self._offline_sinds = None
            if self.wachtrij:
                self._ruim_op()

    @callback
    def _offline_begint(self) -> None:
        self._offline_sinds = dt_util.utcnow()
        if self._offline_gepland is not None:
            self._offline_gepland()
        self._offline_gepland = async_call_later(self.hass, self.offline_minuten * 60, self._offline_controle)

    async def _offline_controle(self, _nu: datetime) -> None:
        self._offline_gepland = None
        s = self._state(K_MELDING_ACTIEF)
        if s is None or s.state != STATE_UNAVAILABLE or self._offline_gemeld:
            return
        self._offline_gemeld = True
        minuten = _komma(self.offline_minuten, 0)
        self._nieuw(Melding(
            "offline", SOORT_CONTROLLER, NIVEAU_WAARSCHUWING, "Warmtepomp: controller offline",
            f"Home Assistant hoort de warmtepomp-controller al {minuten} minuten niet. "
            "De warmtepomp regelt zelf door. Controleer de voeding en de wifi van de controller.",
            spreek=True, naam="offline", via_controller=True,
        ))

    @callback
    def stuur(self, sleutel: str, soort: str, titel: str, tekst: str) -> None:
        """Een melding van een ander onderdeel (de boiler)."""
        niveau = NIVEAU_INFO if soort == SOORT_BOILERPLAN else NIVEAU_WAARSCHUWING
        self._nieuw(Melding(sleutel, soort, niveau, titel, tekst))

    @callback
    def vakantie(self, aan: bool, tekst: str) -> None:
        """Vakantie aan of uit (vanuit de kamerregeling)."""
        self._nieuw(Melding("vakantie", SOORT_VAKANTIE, NIVEAU_INFO,
                            "Warmtepomp: vakantie " + ("aan" if aan else "uit"), tekst))

    # ------------------------------------------------------------ kamers
    @callback
    def _duurt(self, sleutel: str, conditie: bool, nu: datetime, duur: timedelta) -> bool:
        if not conditie:
            self._sinds.pop(sleutel, None)
            return False
        return nu - self._sinds.setdefault(sleutel, nu) >= duur

    def _batterij(self, sensor_id: str) -> str | None:
        if sensor_id not in self._batterijen:
            self._batterijen[sensor_id] = batterij_bij(self.hass, sensor_id)
        return self._batterijen[sensor_id]

    @callback
    def _kamers_bijgewerkt(self) -> None:
        """Na elke berekening van de kamers: sensor weg, batterij, vocht, te koud."""
        if not self._gestart:
            return
        nu = dt_util.utcnow()
        per_sensor: dict[str, list[Kamer]] = {}
        for k in self.regeling.kamers:
            sid = self.eid(k.cfg.get(G_TEMP))
            if sid:
                per_sensor.setdefault(sid, []).append(k)
        actief: dict[str, Melding] = {}
        soorten = self.soorten if self.stand != STAND_UIT else set()
        for sid, kamers in per_sensor.items():
            for m in self._kamer_meldingen(sid, kamers, nu):
                # Wat uit staat, niet bijhouden: anders volgt later een "opgelost"
                # van iets dat nooit gemeld is.
                if m.soort in soorten:
                    actief[m.sleutel] = m
        veranderd = False
        for sleutel, m in actief.items():
            if sleutel not in self._kamer_actief:
                self._kamer_actief[sleutel] = m
                self._nieuw(m)
                veranderd = True
        for sleutel in list(self._kamer_actief):
            if sleutel not in actief:
                m = self._kamer_actief.pop(sleutel)
                self._sinds.pop(sleutel, None)
                self._nieuw(self._kamer_opgelost(m))
                veranderd = True
        if veranderd:
            self._bewaar()

    def _kamer_meldingen(self, sid: str, kamers: list[Kamer], nu: datetime) -> list[Melding]:
        uit: list[Melding] = []
        namen = _namen([k.naam for k in kamers])
        k0 = kamers[0]  # dezelfde sensor, dus dezelfde metingen
        bezig = self._kamer_actief

        def melding(kind: str, soort: str, titel: str, tekst: str, wie: str = namen) -> Melding:
            return Melding(f"{kind}:{sid}", soort, NIVEAU_WAARSCHUWING, titel, tekst, kind=kind, namen=wie)

        # 1. Sensor weg: onbereikbaar, of 6 uur niets gehoord (de regeling zet dan temp op None)
        sleutel = f"weg:{sid}"
        if self._duurt(sleutel, k0.temp is None, nu, SENSOR_WEG_NA):
            uit.append(bezig.get(sleutel) or melding(
                "weg", SOORT_KAMER_SENSOR, f"Warmtepomp: sensor {namen} weg",
                f"De klimaatsensor van {namen} meldt al een tijd niets. De controller zet de groep open. "
                "Controleer de batterij en het Zigbee-bereik."))
        # 2. Batterij bijna leeg (pas weer goed boven de grens plus 10 %)
        sleutel = f"batterij:{sid}"
        bat = self._batterij(sid)
        waarde = _getal(self.hass.states.get(bat)) if bat else None
        if waarde is None:
            if sleutel in bezig:
                uit.append(bezig[sleutel])  # nu onbekend: niet als opgelost zien
        else:
            grens = self.batterij_grens
            laag = waarde < grens or (sleutel in bezig and waarde < grens + BATTERIJ_TERUG)
            if self._duurt(sleutel, laag, nu, timedelta(0)):
                uit.append(bezig.get(sleutel) or melding(
                    "batterij", SOORT_KAMER_SENSOR, f"Warmtepomp: batterij {namen} bijna leeg",
                    f"De batterij van de klimaatsensor van {namen} staat op {_komma(waarde, 0)} %. Vervang hem binnenkort."))
        # 3. Luchtvochtigheid te hoog (alleen kamers die regelen, net als de controller)
        sleutel = f"vocht:{sid}"
        grenzen = [float(g) for k in kamers if k.regelt and (g := k.cfg.get(G_VOCHTGRENS))]
        if grenzen and k0.vocht is not None:
            grens = min(grenzen)
            hoog = k0.vocht > grens or (sleutel in bezig and k0.vocht >= grens - VOCHT_TERUG)
            if self._duurt(sleutel, hoog, nu, VOCHT_DUUR):
                uit.append(bezig.get(sleutel) or melding(
                    "vocht", SOORT_KAMER_VOCHT, f"Warmtepomp: vocht {namen} te hoog",
                    f"De luchtvochtigheid in {namen} is {_komma(k0.vocht, 0)} %, boven de grens van "
                    f"{_komma(grens, 0)} %. Lucht de kamer of zet de afzuiging aan."))
        elif sleutel in bezig and grenzen:
            uit.append(bezig[sleutel])
        # 4. Te koud: 3 uur lang 1,5 graad onder het doel (standaard uit)
        sleutel = f"koud:{sid}"
        if k0.temp is None:
            if sleutel in bezig:
                uit.append(bezig[sleutel])
        else:
            koud = [
                k for k in kamers
                if k.regelt and k.stand == 1 and k.doel is not None and k.modus not in (MODUS_UIT, MODUS_KOELEN)
                and (k0.temp < k.doel - TE_KOUD_MARGE or (sleutel in bezig and k0.temp < k.doel - TE_KOUD_TERUG))
            ]
            if self._duurt(sleutel, bool(koud), nu, TE_KOUD_DUUR):
                wie = _namen([k.naam for k in koud])
                uit.append(bezig.get(sleutel) or melding(
                    "koud", SOORT_KAMER_KOUD, f"Warmtepomp: {wie} te koud",
                    f"Het is in {wie} al 3 uur {_komma(k0.temp)} °C, terwijl {_komma(koud[0].doel)} °C gevraagd wordt.",
                    wie))
        return uit

    @staticmethod
    def _kamer_opgelost(m: Melding) -> Melding:
        teksten = {
            "weg": (f"Warmtepomp: sensor {m.namen} terug", f"De klimaatsensor van {m.namen} meldt weer."),
            "batterij": (f"Warmtepomp: batterij {m.namen} weer goed", f"De batterij van de klimaatsensor van {m.namen} is weer goed."),
            "vocht": (f"Warmtepomp: vocht {m.namen} weer normaal", f"De luchtvochtigheid in {m.namen} is weer onder de grens."),
            "koud": (f"Warmtepomp: {m.namen} weer op temperatuur", f"{m.namen} is weer warm genoeg."),
        }
        titel, tekst = teksten.get(m.kind, (m.titel + " (opgelost)", "Opgelost."))
        return Melding(m.sleutel, m.soort, NIVEAU_OPGELOST, titel, tekst, kind=m.kind, namen=m.namen)

    # ------------------------------------------------------------ versturen
    @callback
    def _nieuw(self, m: Melding) -> None:
        self.hass.async_create_task(self.async_verstuur(m))

    def _id(self, m: Melding) -> str:
        """Melding in Home Assistant en tag op de telefoon: wat bij elkaar hoort, vervangt elkaar."""
        if m.soort == SOORT_CONTROLLER:
            return "warmtepomp_melding"  # zoals de oude blueprint
        return "warmtepomp_" + _slug(m.sleutel)

    async def async_verstuur(self, m: Melding) -> None:
        if m.soort != SOORT_TEST and (self.stand == STAND_UIT or m.soort not in self.soorten):
            return
        naar: list[str] = []
        if self.stand == STAND_MEEKIJKEN and m.via_controller:
            naar.append("alleen getoond (Meekijken)")
        else:
            if await self._dashboard(m):
                naar.append("dashboard")
            if m.niveau != NIVEAU_DASHBOARD:
                naar.extend(await self._telefoon(m))
            if m.niveau == NIVEAU_OPGELOST:
                self._uit_wachtrij(m.sleutel)
            elif m.spreek and self._in_wachtrij(m):
                naar.append("speakers (bij beweging)")
        self.laatste = {
            "titel": m.titel,
            "tekst": m.tekst,
            "soort": m.soort,
            "niveau": m.niveau,
            "tijd": dt_util.as_local(dt_util.utcnow()).isoformat(timespec="seconds"),
            "verstuurd": ", ".join(naar) or "niets",
        }
        self._bewaar()
        self._meld()
        if self.wachtrij:
            await self.async_spreek_wachtrij()

    async def _dashboard(self, m: Melding) -> bool:
        hass = self.hass
        try:
            if m.niveau == NIVEAU_OPGELOST:
                if not hass.services.has_service("persistent_notification", "dismiss"):
                    return False
                await hass.services.async_call(
                    "persistent_notification", "dismiss", {"notification_id": self._id(m)}, blocking=True
                )
                return True
            if not hass.services.has_service("persistent_notification", "create"):
                return False
            moment = dt_util.as_local(dt_util.utcnow()).strftime("%d-%m %H:%M")
            await hass.services.async_call(
                "persistent_notification", "create",
                {"title": m.titel, "message": f"{m.tekst} ({moment})", "notification_id": self._id(m)},
                blocking=True,
            )
            return True
        except Exception as err:  # noqa: BLE001 - een melding mag de rest nooit stoppen
            _LOGGER.warning("Melding in Home Assistant lukt niet: %s", err)
            return False

    async def _telefoon(self, m: Melding) -> list[str]:
        """Naar elke telefoon die deze soort wil (de test naar allebei). Terug: welke gelukt zijn."""
        storing = m.niveau == NIVEAU_STORING
        extra: dict[str, Any] = {
            "tag": "warmtepomp" if m.soort == SOORT_CONTROLLER else self._id(m),
            "channel": "Warmtepomp storing" if storing else "Warmtepomp",
            "clickAction": "/lovelace",
        }
        if storing:
            extra.update({"importance": "high", "priority": "high", "ttl": 0})
        gelukt: list[str] = []
        for nr, naam, diensten, soorten in self.telefoons():
            if m.soort != SOORT_TEST and m.soort not in soorten:
                continue
            raak = False
            for dienst in diensten:
                if not self.hass.services.has_service("notify", dienst):
                    if dienst not in self._telefoon_gewaarschuwd:
                        _LOGGER.warning("Meldingsdienst notify.%s (%s) niet gevonden", dienst, naam)
                        self._telefoon_gewaarschuwd.add(dienst)
                    continue
                try:
                    await self.hass.services.async_call(
                        "notify", dienst, {"title": m.titel, "message": m.tekst, "data": dict(extra)}, blocking=True
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("Melding naar %s (%s) lukt niet: %s", naam, dienst, err)
                    continue
                self._telefoon_gewaarschuwd.discard(dienst)
                raak = True
            if raak:
                gelukt.append(naam)
        return gelukt

    # ------------------------------------------------------------ speakers
    def _in_wachtrij(self, m: Melding) -> bool:
        plekken = sorted(self.speaker_slots())
        if not plekken or not self.eid(self.cfg.get(K_TTS)):
            return False
        self.wachtrij = [w for w in self.wachtrij if w["sleutel"] != m.sleutel]
        self.wachtrij.append({
            "sleutel": m.sleutel, "naam": m.naam, "titel": m.titel, "tekst": m.tekst,
            "speakers": plekken, "sinds": dt_util.utcnow().isoformat(),
        })
        return True

    @callback
    def _uit_wachtrij(self, sleutel: str) -> None:
        voor = len(self.wachtrij)
        self.wachtrij = [w for w in self.wachtrij if w["sleutel"] != sleutel]
        if len(self.wachtrij) != voor:
            self._bewaar()
            self._meld()

    @callback
    def wis_wachtrij(self) -> None:
        """Bevestigd: wat nog wacht, hoeft niet meer gezegd te worden."""
        if self.wachtrij:
            _LOGGER.info("Meldingen bevestigd: %d wachtende uitspraken vervallen", len(self.wachtrij))
            self.wachtrij = []
            self._bewaar()
            self._meld()

    @callback
    def _ruim_op(self) -> None:
        """Weg wat al opgelost is (de controller toont het niet meer)."""
        tekst = self._state(K_CONTROLLER_MELDING)
        actief = self._state(K_MELDING_ACTIEF)

        def geldig(w: dict[str, Any]) -> bool:
            if self.stand == STAND_UIT:
                return False
            if w["sleutel"] == "controller":
                if tekst is None or tekst.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    return True  # controller even weg: we weten het niet, dus laten staan
                return tekst.state == w.get("naam")
            if w["sleutel"] == "offline":
                return actief is not None and actief.state == STATE_UNAVAILABLE
            return True

        voor = len(self.wachtrij)
        self.wachtrij = [w for w in self.wachtrij if geldig(w)]
        if len(self.wachtrij) != voor:
            self._bewaar()
            self._meld()

    def stil_nu(self) -> bool:
        van = _tijd(self.cfg.get(K_STIL_VAN, STANDAARD_STIL_VAN))
        tot = _tijd(self.cfg.get(K_STIL_TOT, STANDAARD_STIL_TOT))
        if van is None or tot is None or van == tot:
            return False
        t = dt_util.as_local(dt_util.utcnow()).time()
        return van <= t < tot if van < tot else (t >= van or t < tot)

    def _iemand_bij(self, beweging: str | None) -> bool:
        st = self.hass.states.get
        if beweging:
            s = st(beweging)
            return s is not None and s.state == STATE_ON
        alle = self._alle_bewegingen()
        if alle:
            return any((s := st(b)) is not None and s.state == STATE_ON for b in alle)
        if self.cfg.get(K_PERSONEN):
            return self.regeling.thuis
        return True

    async def async_spreek_wachtrij(self) -> None:
        """Spreek uit wat wacht, op de speakers waar nu iemand is."""
        async with self._slot:
            if not self.wachtrij:
                return
            self._ruim_op()
            onderhoud = self._state(K_ONDERHOUD_BEZIG)
            if not self.wachtrij or self.stil_nu() or (onderhoud is not None and onderhoud.state == STATE_ON):
                return
            tts = self.eid(self.cfg.get(K_TTS))
            plekken = self.speaker_slots()
            if not tts or not plekken:
                return
            veranderd = False
            for w in self.wachtrij:
                bekend = [n for n in w["speakers"] if n in plekken]
                if bekend != w["speakers"]:
                    w["speakers"], veranderd = bekend, True  # speaker niet meer ingesteld
                nu = [n for n in bekend if self._iemand_bij(plekken[n][1])]
                if not nu:
                    continue
                await self._spreek(tts, [plekken[n][0] for n in nu], w["titel"], w["tekst"])
                w["speakers"] = [n for n in bekend if n not in nu]
                veranderd = True
            if veranderd:
                self.wachtrij = [w for w in self.wachtrij if w["speakers"]]
                self._bewaar()
                self._meld()

    async def _spreek(self, tts: str, spelers: list[str], titel: str, tekst: str) -> None:
        try:
            await self.hass.services.async_call(
                "tts", "speak",
                {
                    "entity_id": tts,
                    "media_player_entity_id": spelers,
                    "language": str(self.cfg.get(K_TAAL) or STANDAARD_TAAL),
                    "message": f"{titel}. {tekst}",
                },
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Uitspreken op %s lukt niet: %s", ", ".join(spelers), err)

    # ------------------------------------------------------------ knoppen
    async def async_test(self) -> None:
        """Testmelding: meteen naar telefoon, dashboard en alle speakers."""
        m = Melding("test", SOORT_TEST, NIVEAU_WAARSCHUWING, "Warmtepomp: testmelding",
                    "Zo ziet een melding van de warmtepomp eruit.")
        naar: list[str] = []
        if await self._dashboard(m):
            naar.append("dashboard")
        naar.extend(await self._telefoon(m))
        tts = self.eid(self.cfg.get(K_TTS))
        plekken = self.speaker_slots()
        if tts and plekken:
            await self._spreek(tts, [s for s, _b in plekken.values()], m.titel,
                               "Hoor je dit, dan werken de speakers.")
            naar.append("speakers")
        self.laatste = {
            "titel": m.titel, "tekst": m.tekst, "soort": m.soort, "niveau": m.niveau,
            "tijd": dt_util.as_local(dt_util.utcnow()).isoformat(timespec="seconds"),
            "verstuurd": ", ".join(naar) or "niets",
        }
        self._bewaar()
        self._meld()

    async def async_bevestig(self) -> None:
        """Wachtende uitspraken vervallen, en de controller krijgt Melding bevestigen (buzzer stil)."""
        self.wis_wachtrij()
        knop = self.eid(self.cfg.get(K_BEVESTIGEN))
        if knop and self.hass.services.has_service("button", "press"):
            try:
                await self.hass.services.async_call("button", "press", {"entity_id": knop}, blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Melding bevestigen op de controller lukt niet: %s", err)

    @callback
    def zet_stand(self, stand: str) -> None:
        if stand in STANDEN and stand != self.stand:
            _LOGGER.info("Meldingen: stand %s", stand)
            self.stand = stand
            if stand == STAND_UIT:
                self.wis_wachtrij()
            self._meld()

    # ------------------------------------------------------------ elke minuut
    async def _tik(self, _nu: datetime) -> None:
        self._controleer()
        if self.wachtrij:
            await self.async_spreek_wachtrij()

    @callback
    def _controleer(self) -> None:
        """Reparaties: oude automatisering, niemand, telefoon niet gevonden."""
        if self._start_op is not None and dt_util.utcnow() - self._start_op < WACHT_NA_START:
            return
        oude = oude_automatiseringen(self.hass, OUDE_MELDINGEN)
        aan = [naam for _eid, naam, is_aan, _bp in oude or [] if is_aan]
        regelen = self.stand == STAND_REGELEN
        self._issue(ISSUE_OUDE_AAN, regelen and bool(aan), {"automatiseringen": ", ".join(aan)})
        self._issue(ISSUE_NIEMAND, oude is not None and not regelen and not aan,
                    {"stand": self.stand.capitalize()})
        for nr, persoon_k, sleutel, issue_id, issue_p in (
                (1, K_PERSOON_1, K_MELDING, ISSUE_TELEFOON, ISSUE_PERSOON),
                (2, K_PERSOON_2, K_MELDING_2, ISSUE_TELEFOON_2, ISSUE_PERSOON_2)):
            persoon = self.eid(self.cfg.get(persoon_k))
            dienst = self._dienst(self.cfg.get(sleutel))
            self._issue(issue_id,
                        self.stand != STAND_UIT and not persoon and bool(dienst)
                        and not self.hass.services.has_service("notify", dienst),
                        {"dienst": f"notify.{dienst}", "telefoon": str(nr)})
            geen = False
            if persoon and self.stand != STAND_UIT:
                diensten = [d for d, _n in apparaten_van(self.hass, persoon) if d not in self.niet_naar]
                geen = not any(self.hass.services.has_service("notify", d) for d in diensten)
            self._issue(issue_p, geen, {"persoon": persoon or "", "nr": str(nr)})

    @callback
    def _issue(self, issue_id: str, actief: bool, plaats: dict[str, str]) -> None:
        if actief:
            ir.async_create_issue(
                self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id, translation_placeholders=plaats or None,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
