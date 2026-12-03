"""Woonkamer naar de UVR (fase I2).

Vervangt de blueprints *Warmtepomp: woonkamer* en *Warmtepomp: thermostaat
woonkamer*. De thermostaat van de woonkamergroep (standaard groep 5) is de
huisthermostaat: zijn doel gaat als gewenste temperatuur naar de controller,
samen met de gemeten temperatuur, verwarmen toegestaan en de koelvraag.

Stand Woonkamer:
  Uit        de integratie doet niets met de woonkamer
  Meekijken  rekent uit wat hij zou sturen en vergelijkt dat met wat de
             controller nu heeft (van de oude automatisering)
  Regelen    stuurt het echt; de oude automatiseringen horen dan uit te staan
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from typing import TYPE_CHECKING

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback

from .const import MODUS_KOELEN, MODUS_UIT, OUDE_BLUEPRINTS, UVR_MAX, UVR_MIN

if TYPE_CHECKING:
    from .kamers import Kamer

_LOGGER = logging.getLogger(__name__)


@dataclass
class NaarUVR:
    """Wat de woonkamer naar de controller stuurt (of zou sturen)."""

    gewenst: float | None = None
    gemeten: float | None = None
    verwarmen: bool = True
    koelvraag: bool = False
    reden: str = ""


def bereken_naar_uvr(k: Kamer) -> NaarUVR:
    """Uit de woonkamer: gewenst (15 tot 25, net als de oude blueprint), gemeten,
    verwarmen toegestaan en koelvraag."""
    uit = NaarUVR()
    uit.gemeten = round(k.temp, 1) if k.temp is not None and 5 <= k.temp <= 35 else None
    uit.koelvraag = k.modus == MODUS_KOELEN
    uit.verwarmen = not uit.koelvraag
    if k.doel is not None:
        uit.gewenst = round(min(UVR_MAX, max(UVR_MIN, k.doel)), 1)
    elif k.modus == MODUS_UIT:
        uit.gewenst = UVR_MIN
    uit.reden = k.reden
    return uit


def getal(hass: HomeAssistant, entity_id: str | None) -> float | None:
    if not entity_id:
        return None
    s = hass.states.get(entity_id)
    if s is None or s.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        return float(s.state)
    except ValueError:
        return None


@callback
def oude_automatiseringen(
    hass: HomeAssistant, blueprints: tuple[str, ...] = OUDE_BLUEPRINTS
) -> list[tuple[str, str, bool, str]] | None:
    """De automatiseringen van de oude blueprints: (entity_id, naam, aan, blueprint).

    None als de automatiseringen (nog) niet te bekijken zijn.
    """
    try:
        from homeassistant.components.automation import blueprint_in_automation  # noqa: PLC0415
    except ImportError:  # pragma: no cover
        return None
    if "automation" not in hass.config.components:
        return None
    uit = []
    for s in hass.states.async_all("automation"):
        pad = blueprint_in_automation(hass, s.entity_id) or ""
        for naam in blueprints:
            if pad.endswith(naam):
                uit.append((s.entity_id, str(s.attributes.get("friendly_name") or s.entity_id), s.state == "on", naam))
    return uit


class WoonkamerSturen:
    """Stuurt de woonkamer naar de controller, alleen wat verandert."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.gemeten_op: datetime | None = None
        self.gemeten_laatst: float | None = None
        self.koel_gezet: bool | None = None
        self.fout: str | None = None

    async def async_stuur(self, naar: NaarUVR, ids: dict[str, str | None], nu: datetime, gemeten_elke) -> None:
        hass = self.hass
        g = hass.states.get(ids["gewenst"]) if ids["gewenst"] else None
        if g is None or g.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            # Controller niet bereikbaar: niets sturen (zoals de oude blueprint).
            return
        try:
            # 1. Gemeten: bij verandering, en minstens elke 5 minuten
            if ids["gemeten"] and naar.gemeten is not None and (
                self.gemeten_laatst is None
                or abs(naar.gemeten - self.gemeten_laatst) > 0.05
                or self.gemeten_op is None
                or nu - self.gemeten_op >= gemeten_elke
            ):
                await hass.services.async_call(
                    "number", "set_value", {"entity_id": ids["gemeten"], "value": naar.gemeten}, blocking=True
                )
                self.gemeten_laatst, self.gemeten_op = naar.gemeten, nu
            # 2. Gewenst: alleen als hij verandert
            nu_gewenst = getal(hass, ids["gewenst"])
            if ids["gewenst"] and naar.gewenst is not None and (
                nu_gewenst is None or abs(nu_gewenst - naar.gewenst) > 0.05
            ):
                await hass.services.async_call(
                    "number", "set_value", {"entity_id": ids["gewenst"], "value": naar.gewenst}, blocking=True
                )
            # 3. Koelvraag en verwarmen toegestaan
            for sleutel, moet in (("koelvraag", naar.koelvraag), ("verwarmen", naar.verwarmen)):
                eid = ids[sleutel]
                if not eid:
                    continue
                s = hass.states.get(eid)
                if s is None or s.state not in ("on", "off"):
                    continue
                if (s.state == "on") != moet:
                    if sleutel == "koelvraag":
                        self.koel_gezet = moet
                    await hass.services.async_call(
                        eid.split(".")[0], "turn_on" if moet else "turn_off", {"entity_id": eid}, blocking=True
                    )
        except Exception as err:  # noqa: BLE001 - de controller kan even weg zijn
            if self.fout is None:
                _LOGGER.warning("Woonkamer naar de controller sturen lukt niet: %s", err)
            self.fout = str(err)
            return
        if self.fout is not None:
            _LOGGER.info("Woonkamer gaat weer naar de controller")
        self.fout = None
