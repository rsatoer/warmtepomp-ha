"""Test van de integratie Warmtepomp met een nagemaakte Home Assistant.

Draaien (voluptuous nodig: pip install voluptuous, of VOLUPTUOUS=/pad/naar/clone):
    python3 tests_integratie/test_integratie.py
Eindigt met ALLES OK.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import importlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER / "ha_stub"))
sys.path.insert(0, str(HIER.parent / "custom_components"))
if os.environ.get("VOLUPTUOUS"):
    sys.path.insert(0, os.environ["VOLUPTUOUS"])

import voluptuous as vol  # noqa: E402
import yaml  # noqa: E402

from homeassistant.config_entries import ConfigEntry  # noqa: E402
from homeassistant.core import HomeAssistant, State  # noqa: E402
from homeassistant.helpers import entity_registry as er, issue_registry as ir  # noqa: E402
from homeassistant.helpers.restore_state import OPGESLAGEN  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402

import warmtepomp  # noqa: E402
from warmtepomp import config_flow as cf  # noqa: E402
from warmtepomp.const import DOMAIN  # noqa: E402
from warmtepomp import boiler as warmtepomp_boiler  # noqa: E402
from warmtepomp.dashboard import maak_dashboard  # noqa: E402

NL = json.loads((HIER.parent / "custom_components/warmtepomp/translations/nl.json").read_text(encoding="utf-8"))
EN = json.loads((HIER.parent / "custom_components/warmtepomp/translations/en.json").read_text(encoding="utf-8"))
TELLER = [0]


def ok(voorwaarde: bool, tekst: str) -> None:
    TELLER[0] += 1
    if not voorwaarde:
        raise AssertionError(tekst)
    print(f"  ok  {tekst}")


# ------------------------------------------------------------------ omgeving
def maak_hass(map_: str) -> HomeAssistant:
    hass = HomeAssistant(map_)
    reg = er.async_get(hass)

    def s(entity_id, state, attrs=None, **tijden):
        """Een entiteit zoals uit de UI: met een vast nummer in het register."""
        if reg.async_get(entity_id) is None:
            reg.async_get_or_create(entity_id.split(".")[0], "test", entity_id, entity_id)
        hass.states.async_set(entity_id, state, attrs, **tijden)
    for kamer, t, h in (("badkamer", 18.0, 70), ("slaapkamer", 17.5, 55), ("hobbykamer", 22.0, 45),
                        ("kinderkamer", 18.9, 50), ("woonkamer", 19.6, 49)):
        s(f"sensor.klimaat_{kamer}_temperature", t, {"device_class": "temperature"})
        s(f"sensor.klimaat_{kamer}_humidity", h, {"device_class": "humidity"})
        s(f"sensor.klimaat_{kamer}_battery", 90, {"device_class": "battery"})
    s("sensor.buiten_temperatuur_badkamerraam", 3.0, {"device_class": "temperature"})
    s("sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling", "Woonkamer")
    s("switch.schuur_ketelruimte_warmtepomp_esp_vakantie", "off")
    s("input_number.woonkamer_comfort", 19.5)
    s("input_number.woonkamer_laag", 18.5)
    s("input_number.woonkamer_toeslag_thuis", 1.0)
    s("input_number.woonkamer_vakantie", 15.0)
    s("schedule.warmtepomp_comfort", "on")
    s("person.robert", "home", {"friendly_name": "Robert", "device_trackers": ["device_tracker.pixel", "device_tracker.gps_robert"]})
    s("person.partner", "not_home")
    s("binary_sensor.beweging_woonkamer", "off", {"device_class": "motion"},
      last_changed=dt_util.NU[0] - timedelta(hours=2))
    # De controller: woonkamer naar de UVR
    s("number.schuur_ketelruimte_warmtepomp_esp_gemeten_temperatuur_woonkamer", 19.6)
    s("number.schuur_ketelruimte_warmtepomp_esp_gewenste_temperatuur_woonkamer", 20.0)
    s("switch.schuur_ketelruimte_warmtepomp_esp_verwarmen_toegestaan", "on")
    s("switch.schuur_ketelruimte_warmtepomp_esp_koelvraag", "off")
    # De oude automatiseringen (uit de blueprints)
    s("automation.warmtepomp_woonkamer", "on", {"friendly_name": "Warmtepomp woonkamer"})
    s("automation.warmtepomp_thermostaat", "on", {"friendly_name": "Warmtepomp thermostaat"})
    s("automation.licht_gang", "on", {"friendly_name": "Licht gang"})
    s("automation.warmtepomp_meldingen", "on", {"friendly_name": "Warmtepomp meldingen"})
    hass.data["automation_blueprints"] = {
        "automation.warmtepomp_woonkamer": "rsatoer/warmtepomp_woonkamer.yaml",
        "automation.warmtepomp_thermostaat": "rsatoer/warmtepomp_thermostaat.yaml",
        "automation.licht_gang": "homeassistant/motion_light.yaml",
        "automation.warmtepomp_meldingen": "rsatoer/warmtepomp_meldingen.yaml",
    }
    # De controller: meldingen
    s("sensor.schuur_ketelruimte_warmtepomp_esp_melding", "Geen")
    s("binary_sensor.schuur_ketelruimte_warmtepomp_esp_melding_actief", "off", {"device_class": "problem"})
    s("binary_sensor.schuur_ketelruimte_warmtepomp_esp_onderhoud_bezig", "off")
    s("button.schuur_ketelruimte_warmtepomp_esp_melding_bevestigen", "unknown")
    s("tts.google_translate_en_com", "unknown")
    for kamer in ("woonkamer", "slaapkamer", "hobbykamer", "kinderkamer"):
        s(f"media_player.{kamer}", "idle")
    s("binary_sensor.beweging_hobbykamer", "off", {"device_class": "motion"},
      last_changed=dt_util.NU[0] - timedelta(hours=2))
    # De controller: boiler (I3b)
    P = "schuur_ketelruimte_warmtepomp_esp_"
    s(f"sensor.{P}boiler_s6", 41.0, {"device_class": "temperature"})
    s(f"switch.{P}boiler_regelen_door_esp", "on")
    s(f"binary_sensor.{P}boiler_wordt_geladen", "off")
    s(f"number.{P}nachtladen_van", 2.0)
    s(f"number.{P}nachtladen_tot", 3.0)
    s(f"number.{P}avondcheck_om", 17.0)
    s(f"number.{P}avondcheck_s_nachts_laden_onder", 45.0)
    s(f"number.{P}zonneladen_start_bij_teruglevering", 2.5)
    s(f"button.{P}boiler_een_keer_laden", "unknown")
    s(f"sensor.{P}boiler_laden_reden", "Geen")
    s("sensor.schuur_ketelruimte_warmtepomp_controller_laadvermogen_boiler_gemeten", 3000.0, {"device_class": "power"})
    s("sensor.energy_production_today", 12.0)
    s("sensor.energy_production_tomorrow", 3.1)
    s("sensor.power_highest_peak_time_today", "2026-12-02T11:30:00+00:00", {"device_class": "timestamp"})
    s("input_number.boiler_zon_drempel", 10.0)
    s("input_boolean.boiler_weekend_overdag", "off")
    s("input_select.energiecontract", "Variabel")
    s("automation.warmtepomp_boiler", "on", {"friendly_name": "Warmtepomp boiler"})
    hass.data["automation_blueprints"]["automation.warmtepomp_boiler"] = "rsatoer/warmtepomp_boiler.yaml"
    hass.config.components.add("automation")
    hass.services.async_register("esphome", "warmtepomp_esp_kamers")
    hass.services.async_register("esphome", "warmtepomp_esp_boiler_laden")

    def nummer(data):
        st = hass.states.get(data["entity_id"])
        hass.states.async_set(data["entity_id"], data["value"], st.attributes if st else None)

    def schakel(aan):
        def f(data):
            st = hass.states.get(data["entity_id"])
            hass.states.async_set(data["entity_id"], "on" if aan else "off", st.attributes if st else None)
        return f

    hass.services.async_register("persistent_notification", "create")
    hass.services.async_register("persistent_notification", "dismiss")
    hass.services.async_register("tts", "speak")
    hass.services.async_register("button", "press")
    hass.services.async_register("notify", "mobile_app_pixel")
    hass.services.async_register("notify", "send_message")
    hass.services.async_register("notify", "persistent_notification")
    hass.services.async_register("number", "set_value", nummer)
    hass.services.async_register("switch", "turn_on", schakel(True))
    hass.services.async_register("switch", "turn_off", schakel(False))
    hass.config_entries = NepEntries(hass)
    # De Home Assistant-app op de telefoon van Robert (mobile_app): tracker + registratie
    app = ConfigEntry("app_pixel", {"device_name": "Pixel"}, title="Pixel")
    app.domain = "mobile_app"
    hass.config_entries.andere = {"app_pixel": app}
    er.async_get(hass).async_get_or_create("device_tracker", "mobile_app", "pixel-tracker", "device_tracker.pixel",
                                           config_entry_id="app_pixel")
    s("device_tracker.pixel", "home", {"source_type": "gps"})
    return hass


def slug(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


class NepEntries:
    """Zoals hass.config_entries: platforms opzetten en entiteiten toevoegen."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.entiteiten: list = []

    def async_entries(self, domain=None):
        return list(getattr(self, "nep_entries", {}).get(domain, []))

    def async_get_entry(self, entry_id):
        for lijst in getattr(self, "nep_entries", {}).values():
            for e in lijst:
                if e.entry_id == entry_id:
                    return e
        return getattr(self, "andere", {}).get(entry_id)

    async def async_forward_entry_setups(self, entry, platforms):
        for p in platforms:
            mod = importlib.import_module(f"warmtepomp.{p.value}")
            nieuw: list = []
            await mod.async_setup_entry(self.hass, entry, lambda ents, *a: nieuw.extend(ents))
            for e in nieuw:
                e.hass = self.hass
                apparaat = (e._attr_device_info or {}).get("name", "")
                naam = e._attr_name
                vert = NL["entity"].get(p.value, {}).get(e._attr_translation_key or "", {})
                if e._attr_translation_key:
                    ok_vert = vert and ("name" in vert or e._attr_name is None)
                    assert ok_vert, f"geen vertaling voor {p.value}.{e._attr_translation_key}"
                if "name" in vert:
                    naam = vert["name"]
                assert e._attr_has_entity_name, "has_entity_name hoort aan te staan"
                e.entity_id = f"{p.value}.{slug(apparaat + ' ' + (naam or ''))}"
                reg = er.async_get(self.hass)
                if reg.async_get_entity_id(p.value, DOMAIN, e.unique_id) is None:
                    reg.async_get_or_create(p.value, DOMAIN, e.unique_id, e.entity_id)
                else:
                    e.entity_id = reg.async_get_entity_id(p.value, DOMAIN, e.unique_id)
                await e.async_added_to_hass()
                e.async_write_ha_state()
                self.entiteiten.append(e)

    def async_update_entry(self, entry, *, data=None, options=None, minor_version=None):
        if data is not None:
            entry.data = dict(data)
        if options is not None:
            entry.options = dict(options)
        if minor_version is not None:
            entry.minor_version = minor_version

    async def async_unload_platforms(self, entry, platforms):
        for e in self.entiteiten:
            await e.async_remove()
            self.hass.states.async_remove(e.entity_id)
        self.entiteiten.clear()
        return True


async def tijd(hass: HomeAssistant, seconden: float) -> None:
    """Laat de tijd lopen: geplande acties en de minuuttik."""
    eind = dt_util.NU[0] + timedelta(seconds=seconden)
    while True:
        volgende_min = (dt_util.NU[0].replace(second=0, microsecond=0) + timedelta(minutes=1))
        later = [x for x in hass._later if x[2]]
        momenten = [x[0] for x in later] + [volgende_min]
        moment = min(momenten)
        if moment > eind:
            dt_util.NU[0] = eind
            for _ in range(3):
                await asyncio.sleep(0)  # meldingen (taken) laten lopen
            return
        dt_util.NU[0] = moment
        for x in later:
            if x[2] and x[0] <= moment:
                x[2] = False
                await x[1](moment)
        if moment == volgende_min:
            for actie in list(hass._intervallen):
                await actie(moment)
        hass._later = [x for x in hass._later if x[2]]


def invoer_uit_schema(schema: vol.Schema, wijzig: dict | None = None) -> dict:
    """Wat de gebruiker ziet als hij niets verandert: standaard of voorstel."""
    uit = {}
    for sleutel in schema.schema:
        naam = str(sleutel)
        voorstel = (getattr(sleutel, "description", None) or {}).get("suggested_value")
        if sleutel.default is not vol.UNDEFINED:
            uit[naam] = sleutel.default()
        elif voorstel is not None:
            uit[naam] = voorstel
    uit.update(wijzig or {})
    uit = {k: v for k, v in uit.items() if v is not None}
    return schema(uit)


def velden(schema: vol.Schema) -> set[str]:
    return {str(k) for k in schema.schema}


def controleer_vertaling(soort: str, stap: str, resultaat: dict) -> None:
    for taal, t in (("nl", NL), ("en", EN)):
        s = t[soort]["step"].get(stap)
        ok(s is not None, f"{taal}: {soort}.{stap} heeft een tekst")
        ontbreekt = velden(resultaat["data_schema"]) - set(s.get("data", {}))
        ok(not ontbreekt, f"{taal}: {soort}.{stap} heeft alle veldnamen {sorted(ontbreekt) or ''}")
        plaats = set(re.findall(r"{(\w+)}", s.get("title", "") + s.get("description", "")))
        gegeven = set((resultaat.get("description_placeholders") or {}).keys())
        ok(plaats <= gegeven, f"{taal}: {soort}.{stap} plaatshouders {sorted(plaats)} worden ingevuld")
        for fout in resultaat["errors"].values():
            ok(fout in t[soort]["error"], f"{taal}: foutmelding {fout} bestaat")


# ------------------------------------------------------------------ tests
async def test_wizard(hass: HomeAssistant) -> dict:
    print("Wizard")
    f = cf.WarmtepompConfigFlow()
    f.hass = hass
    r = await f.async_step_user()
    ok(r["type"] == "form" and r["step_id"] == "user", "stap 1: controller")
    controleer_vertaling("config", "user", r)
    voorstel = {str(k): (getattr(k, "description", None) or {}).get("suggested_value") for k in r["data_schema"].schema}
    ok(voorstel["kamerregeling"] == "sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling", "sensor Kamerregeling gevonden")
    ok(voorstel["vakantie"] == "switch.schuur_ketelruimte_warmtepomp_esp_vakantie", "schakelaar Vakantie gevonden")
    ok(voorstel["controller_melding"] == "sensor.schuur_ketelruimte_warmtepomp_esp_melding"
       and voorstel["melding_actief"] == "binary_sensor.schuur_ketelruimte_warmtepomp_esp_melding_actief"
       and voorstel["onderhoud_bezig"] == "binary_sensor.schuur_ketelruimte_warmtepomp_esp_onderhoud_bezig"
       and voorstel["bevestigen"] == "button.schuur_ketelruimte_warmtepomp_esp_melding_bevestigen",
       "entiteiten van de controller voor meldingen gevonden (bij Controller)")
    fout = await f.async_step_user({"dienst": "Warmtepomp ESP!"})
    ok(fout["errors"] == {"dienst": "dienst_ongeldig"}, "ongeldige actienaam geweigerd")
    controleer_vertaling("config", "user", fout)
    r = await f.async_step_user(invoer_uit_schema(r["data_schema"], {"dienst": "esphome.warmtepomp_esp_kamers"}))
    ok(f._data["dienst"] == "warmtepomp_esp_kamers", "esphome. voor de actienaam wordt weggehaald")
    for nr in range(1, 7):
        ok(r["type"] == "form" and r["step_id"] == f"groep_{nr}", f"stap groep {nr}")
        controleer_vertaling("config", f"groep_{nr}", r)
        inv = invoer_uit_schema(r["data_schema"])
        if nr == 1:
            ok(inv["temp"] == "sensor.klimaat_badkamer_temperature", "groep 1: klimaatsensor badkamer (niet de buitensensor)")
            ok(inv["vocht"] == "sensor.klimaat_badkamer_humidity", "groep 1: vochtsensor badkamer")
            ok("schema" not in inv, "groep 1: geen weekschema voorgesteld")
            fout = await f.async_step_groep_1({**inv, "temp": None} if False else {k: v for k, v in inv.items() if k != "temp"})
            ok(fout["errors"] == {"temp": "temp_nodig"}, "regelen zonder sensor geweigerd")
            controleer_vertaling("config", "groep_1", fout)
            fout = await f.async_step_groep_1({**inv, "laag": 21.0})
            ok(fout["errors"] == {"laag": "laag_boven_comfort"}, "laag boven comfort geweigerd")
        if nr == 4:
            ok(inv["naam"] == "Kinderkamer" and inv["temp"] == "sensor.klimaat_kinderkamer_temperature", "groep 4: kinderkamer")
            lang, _ = cf.groep_uit_invoer({**inv, "naam": "Kamer van de kinderen, beneden"}, 4)
            ok(lang["naam"] == "Kamer van de kindere", "naam ingekort tot 20 tekens")
        if nr == 5:
            ok(inv["comfort"] == 19.5 and inv["laag"] == 18.5 and inv["toeslag"] == 1.0, "groep 5: temperaturen uit de woonkamer-helpers")
            ok(inv["schema"] == "schedule.warmtepomp_comfort", "groep 5: weekschema van de woonkamer")
        if nr == 6:
            ok(inv["temp"] == "sensor.klimaat_woonkamer_temperature", "groep 6: keuken deelt de sensor van de woonkamer")
        r = await getattr(f, f"async_step_groep_{nr}")(inv)
    ok(r["step_id"] == "aanwezigheid", "stap aanwezigheid")
    controleer_vertaling("config", "aanwezigheid", r)
    inv = invoer_uit_schema(r["data_schema"])
    ok(inv["personen"] == ["person.partner", "person.robert"], "personen voorgesteld")
    ok(inv["bewegingen"] == ["binary_sensor.beweging_woonkamer"], "bewegingssensor woonkamer voorgesteld")
    ok(inv["vakantie_temp"] == 15.0, "vakantietemperatuur uit de helper")
    ok("melding" not in inv, "telefoon staat niet meer bij aanwezigheid")
    r = await f.async_step_aanwezigheid(inv)
    ok(r["step_id"] == "meldingen", "stap meldingen")
    controleer_vertaling("config", "meldingen", r)
    inv = invoer_uit_schema(r["data_schema"])
    ok(set(inv) == {"melding_soorten", "batterij_grens", "offline_minuten"}, "Meldingen: welke: alleen de soorten en de grenzen")
    ok("| Persoon 1 en 2 |" in NL["config"]["step"]["meldingen"]["description"], "uitleg: waar een melding heen gaat")
    ok(inv["melding_soorten"] == ["controller", "kamer_sensor", "kamer_vocht", "vakantie", "boiler", "boilerplan"],
       "standaard alles behalve te koud")
    ok(set(NL["selector"]["melding_soorten"]["options"]) == {"controller", "kamer_sensor", "kamer_vocht", "kamer_koud", "vakantie", "boiler", "boilerplan"},
       "soorten meldingen vertaald")
    r = await f.async_step_meldingen(inv)
    ok(r["step_id"] == "telefoon", "stap telefoon")
    controleer_vertaling("config", "telefoon", r)
    keuzes = next(v for k, v in r["data_schema"].schema.items() if str(k) == "niet_naar").config["options"]
    ok(keuzes == [{"value": "mobile_app_pixel", "label": "Pixel (Robert)"}], "Niet naar: alleen apparaten met de app, met hun naam en van wie")
    sel_p = next(v for k, v in r["data_schema"].schema.items() if str(k) == "persoon_1")
    ok(sel_p.config["filter"]["domain"] == "person", "persoon kiezen uit de personen")
    inv = invoer_uit_schema(r["data_schema"])
    ok(inv["persoon_1"] == "person.robert", "persoon 1 voorgesteld: de enige met de app")
    ok(inv["melding_soorten_1"] == inv["melding_soorten_2"] == ["controller", "kamer_sensor", "kamer_vocht", "kamer_koud", "vakantie",
                                                               "boiler", "boilerplan"],
       "per persoon standaard alles aangevinkt")
    ok("persoon_2" not in inv and inv.get("niet_naar") == [], "persoon 2 standaard leeg, niets uitgesloten")
    r = await f.async_step_telefoon(inv)
    ok(r["step_id"] == "speakers", "stap speakers")
    controleer_vertaling("config", "speakers", r)
    inv = invoer_uit_schema(r["data_schema"], {
        "speaker_1": "media_player.woonkamer", "speaker_1_beweging": "binary_sensor.beweging_woonkamer",
        "speaker_2": "media_player.slaapkamer",
        "speaker_3": "media_player.hobbykamer", "speaker_3_beweging": "binary_sensor.beweging_hobbykamer",
        "speaker_4_beweging": "binary_sensor.beweging_woonkamer",
    })
    ok(inv["tts"] == "tts.google_translate_en_com" and inv["taal"] == "nl", "spraakdienst en taal voorgesteld")
    ok(inv["stil_van"] == "22:00:00" and inv["stil_tot"] == "07:30:00", "stille uren 22:00 tot 07:30")
    ok(cf.speakers_uit_invoer(inv)["speaker_4_beweging"] is None, "bewegingssensor zonder speaker telt niet")
    r = await f.async_step_speakers(inv)
    ok(r["step_id"] == "energie", "stap energiecontract")
    controleer_vertaling("config", "energie", r)
    inv = invoer_uit_schema(r["data_schema"])
    ok(inv["contract"] == "variabel" and inv["dal_van"] == "23:00:00" and inv["dal_weekend"] is True
       and "prijs_normaal" not in inv and "terugleververgoeding" not in inv,
       "contract Variabel uit de oude helper, prijzen leeg")
    ok(set(NL["selector"]["contract"]["options"]) == {"vast", "variabel", "dynamisch"}, "soorten contract vertaald")
    ok(cf.energie_uit_invoer(inv)["prijs_normaal"] is None, "lege prijs wordt None (geen advies)")
    r = await f.async_step_energie(inv)
    ok(r["step_id"] == "boiler", "stap boiler")
    controleer_vertaling("config", "boiler", r)
    inv = invoer_uit_schema(r["data_schema"])
    ok(inv["zon_morgen"] == "sensor.energy_production_tomorrow" and inv["min_startgrens"] == 1.5
       and inv["zon_drempel"] == 10.0 and inv["grens_normaal"] == 45.0 and inv["grens_wacht"] == 40.0
       and inv["optie_boilerkaart"] is False, "Forecast.Solar en de oude helpers voorgesteld, opties uit")
    r = await f.async_step_boiler({**inv, "grens_wacht": 46.0})
    ok(r["errors"] == {"grens_wacht": "wacht_boven_normaal"}, "wachtgrens boven de normale grens: fout")
    r = await f.async_step_boiler(inv)
    ok(r["step_id"] == "boiler_controller", "stap boiler: controller")
    controleer_vertaling("config", "boiler_controller", r)
    inv = invoer_uit_schema(r["data_schema"])
    ok(len([v for v in inv.values() if v]) == 11 and inv["boiler_avond_grens"].endswith("_avondcheck_s_nachts_laden_onder")
       and inv["boiler_laadvermogen"].endswith("_laadvermogen_boiler_gemeten"), "alle 11 boiler-entiteiten van de controller gevonden")
    r = await f.async_step_boiler_controller(inv)
    ok(r["step_id"] == "stand", "stap stand")
    controleer_vertaling("config", "stand", r)
    ok(set(NL["selector"]["stand"]["options"]) == {"uit", "meekijken", "regelen"}, "keuzes van stand vertaald")
    r = await f.async_step_stand(invoer_uit_schema(r["data_schema"]))
    ok(r["type"] == "create_entry" and r["data"]["stand"] == "meekijken" and r["data"]["stand_meldingen"] == "meekijken"
       and r["data"]["stand_boiler"] == "meekijken",
       "klaar: alle standen Meekijken")
    ok("." not in r["data"]["speaker_1"] and "." not in r["data"]["controller_melding"], "speakers en controller als vast nummer")
    g = r["data"]["groepen"]
    reg = er.async_get(hass)
    ok("." not in g[0]["temp"] and er.async_resolve_entity_id(reg, g[0]["temp"]) == "sensor.klimaat_badkamer_temperature",
       "bewaard als vast nummer, niet als entity-ID")
    ok(all("." not in p for p in r["data"]["personen"]) and "." not in r["data"]["kamerregeling"], "ook personen en controller als vast nummer")
    ok(len(g) == 6 and [x["naam"] for x in g] == ["Badkamer", "Slaapkamer", "Hobbykamer", "Kinderkamer", "Woonkamer", "Keuken"],
       "zes groepen met hun namen")
    return r["data"]


def laatste(hass: HomeAssistant) -> dict:
    """De laatste gegevens die naar de controller gingen (actie kamers)."""
    return [d for (a, b, d) in hass.services.aanroepen if a == "esphome" and b.endswith("_kamers")][-1]


async def test_regeling(hass: HomeAssistant, data: dict, map_: str) -> ConfigEntry:
    print("Regeling")
    OPGESLAGEN["climate.warmtepomp_slaapkamer"] = State("climate.warmtepomp_slaapkamer", "heat", {"handmatig": 21.5})
    entry = ConfigEntry("e1", data)
    ok(await warmtepomp.async_setup_entry(hass, entry), "integratie opgezet")
    ids = sorted(e.entity_id for e in hass.config_entries.entiteiten)
    ok("climate.warmtepomp_badkamer" in ids and "sensor.warmtepomp_badkamer_dauwpunt" in ids
       and "sensor.warmtepomp_badkamer_doel_nu" in ids and "select.warmtepomp_kamers_stand" in ids,
       "entiteiten: climate.warmtepomp_badkamer, sensor ..._dauwpunt, ..._doel_nu, select.warmtepomp_kamers_stand")
    ok(sum(i.startswith("climate.") for i in ids) == 6, "zes thermostaten")
    ok(not hass.services.aanroepen, "nog niets gestuurd voor de wachttijd")
    await tijd(hass, 4)
    ok(len(hass.services.aanroepen) == 1, "na 3 seconden de kamers naar de controller")
    d = laatste(hass)
    ok(set(d) == {"temp", "vocht", "doel", "stand", "bodem", "vocht_max", "naam"} and all(len(v) == 6 for v in d.values()),
       "zeven lijsten van zes")
    ok(d["temp"] == [18.0, 17.5, 22.0, 18.9, 19.6, 19.6], f"temperaturen {d['temp']}")
    ok(d["vocht"] == [70.0, 55.0, 45.0, 50.0, 49.0, 49.0], "vocht")
    ok(d["doel"] == [19.0, 21.5, 16.0, 19.0, 20.5, 20.5], f"doelen (slaapkamer handmatig teruggezet) {d['doel']}")
    ok(d["stand"] == [1, 1, 1, 1, 1, 1], "alle groepen regelen")
    ok(d["bodem"] == [15.0] * 6 and d["vocht_max"] == [85.0, 75.0, 75.0, 75.0, 75.0, 75.0], "bodem en vochtgrens")
    ok(d["naam"][3] == "Kinderkamer", "naam groep 4")
    st = hass.states.get("climate.warmtepomp_slaapkamer")
    ok(st.state == "heat" and st.attributes["temperature"] == 21.5 and st.attributes["reden"] == "handmatig",
       "slaapkamer: Handmatig 21,5 teruggezet na herstart")
    st = hass.states.get("climate.warmtepomp_woonkamer")
    ok(st.attributes["reden"] == "comfort (weekschema) met toeslag, iemand thuis", f"woonkamer reden: {st.attributes['reden']}")
    ok(hass.states.get("sensor.warmtepomp_badkamer_dauwpunt").state == "12.4", "dauwpunt badkamer 12,4 (18 °C, 70 %)")
    ok(hass.states.get("sensor.warmtepomp_woonkamer_doel_nu").state == "20.5", "doel woonkamer 20,5")

    print("Elke minuut")
    n = len(hass.services.aanroepen)
    await tijd(hass, 120)
    ok(len(hass.services.aanroepen) == n + 2, "twee minuten: twee keer gestuurd")

    print("Weekschema, beweging, vakantie")
    hass.states.async_set("schedule.warmtepomp_comfort", "off")
    await tijd(hass, 4)
    ok(laatste(hass)["doel"][4:] == [18.5, 18.5], "buiten het weekschema: laag 18,5")
    hass.states.async_set("schedule.warmtepomp_comfort", "on")
    hass.states.async_set("person.robert", "not_home", hass.states.get("person.robert").attributes)
    await tijd(hass, 4)
    ok(laatste(hass)["doel"][4] == 19.5, "niemand thuis: comfort zonder toeslag")
    hass.states.async_set("binary_sensor.beweging_woonkamer", "on", {"device_class": "motion"})
    await tijd(hass, 4)
    ok(laatste(hass)["doel"][4] == 20.5, "beweging: toeslag")
    hass.states.async_set("binary_sensor.beweging_woonkamer", "off", {"device_class": "motion"})
    await tijd(hass, 20 * 60)
    ok(laatste(hass)["doel"][4] == 20.5, "20 minuten na beweging: nog toeslag")
    await tijd(hass, 11 * 60)
    ok(laatste(hass)["doel"][4] == 19.5, "31 minuten na beweging: geen toeslag meer")
    hass.states.async_set("switch.schuur_ketelruimte_warmtepomp_esp_vakantie", "on")
    await tijd(hass, 4)
    ok(laatste(hass)["doel"] == [15.0] * 6, "vakantie: overal 15")
    hass.states.async_set("switch.schuur_ketelruimte_warmtepomp_esp_vakantie", "off")
    hass.states.async_set("person.robert", "home", hass.states.get("person.robert").attributes)
    await tijd(hass, 4)

    print("Thermostaat bedienen")
    hobby = next(e for e in hass.config_entries.entiteiten if e.entity_id == "climate.warmtepomp_hobbykamer")
    await hobby.async_turn_off()
    await tijd(hass, 4)
    d = laatste(hass)
    ok(d["stand"][2] == 2 and d["doel"][2] == 0.0 and d["bodem"][2] == 15.0, "hobbykamer Uit: stand 2, doel 0, bodem 15")
    st = hass.states.get("climate.warmtepomp_hobbykamer")
    ok(st.state == "off" and st.attributes["temperature"] is None, "thermostaat hobbykamer staat uit")
    ok(hass.states.get("sensor.warmtepomp_hobbykamer_doel_nu").state == "15.0", "doel nu bij Uit: de bodemtemperatuur")
    bad = next(e for e in hass.config_entries.entiteiten if e.entity_id == "climate.warmtepomp_badkamer")
    await bad.async_set_temperature(temperature=21.0)
    await tijd(hass, 4)
    ok(laatste(hass)["doel"][0] == 21.0 and hass.states.get("climate.warmtepomp_badkamer").state == "heat",
       "draaien aan de badkamer: Handmatig 21")
    await bad.async_set_temperature(temperature=30.0)
    ok(bad.kamer.doel == 25.0, "hoger dan 25 wordt 25 (gelijk aan de controller)")
    await bad.async_set_hvac_mode("auto")
    await tijd(hass, 4)
    ok(laatste(hass)["doel"][0] == 19.0, "terug naar Automatisch: 19")
    await hobby.async_turn_on()

    print("Sensor weg")
    hass.states.async_set("sensor.klimaat_badkamer_temperature", "unavailable", {"device_class": "temperature"})
    await tijd(hass, 4)
    ok(laatste(hass)["temp"][0] == -100.0 and laatste(hass)["stand"][0] == 1, "sensor weg: -100, de controller zet de klep open")
    ok(hass.states.get("sensor.warmtepomp_badkamer_dauwpunt").state == "unknown", "dauwpunt onbekend")
    hass.states.async_set("sensor.klimaat_badkamer_temperature", 18.2, {"device_class": "temperature"})
    await tijd(hass, 4)
    ok(laatste(hass)["temp"][0] == 18.2, "sensor terug")
    for uur in range(5):
        await tijd(hass, 3600)
        hass.states.async_set("sensor.klimaat_badkamer_humidity", 70 + uur, {"device_class": "humidity"})
    await tijd(hass, 3600 + 60)
    ok(laatste(hass)["temp"][0] == 18.2, "temperatuur 6 uur gelijk maar het vocht verandert: sensor leeft")
    await tijd(hass, 6 * 3600)
    d = laatste(hass)
    ok(d["temp"][0] == -100.0 and d["vocht"][0] == -1.0, "temperatuur en vocht ruim 6 uur niets: telt als weg")
    hass.states.async_set("sensor.klimaat_badkamer_temperature", 18.2, {"device_class": "temperature"})
    await tijd(hass, 60)
    ok(laatste(hass)["temp"][0] == 18.2, "zelfde waarde opnieuw gemeld (last_reported): weer goed")
    return entry


async def test_stand_en_reparaties(hass: HomeAssistant, entry: ConfigEntry) -> None:
    print("Stand en reparaties")
    sel_ = next(e for e in hass.config_entries.entiteiten if e.entity_id == "select.warmtepomp_kamers_stand")
    ok(not ir.ISSUES, "Meekijken en controller op Woonkamer: geen waarschuwing")
    await sel_.async_select_option("regelen")
    await tijd(hass, 4)
    ok((DOMAIN, "controller_op_woonkamer") in ir.ISSUES, "Regelen maar controller op Woonkamer: waarschuwing")
    hass.states.async_set("sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling", "Per kamer, alleen tonen (geen stelmotoren)")
    await tijd(hass, 4)
    ok(not ir.ISSUES, "controller op Per kamer: waarschuwing weg")
    await sel_.async_select_option("meekijken")
    await tijd(hass, 4)
    i = ir.ISSUES.get((DOMAIN, "controller_regelt_per_kamer"))
    ok(i is not None and i["plaats"] == {"stand": "Meekijken"}, "Meekijken maar controller Per kamer: waarschuwing")
    hass.states.async_set("sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling", "Woonkamer")
    await tijd(hass, 4)
    ok(not ir.ISSUES, "terug op Woonkamer: geen waarschuwing")
    for issue in ("controller_niet_gevonden", "controller_op_woonkamer", "controller_regelt_per_kamer"):
        for taal, t in (("nl", NL), ("en", EN)):
            ok(issue in t["issues"] and {"title", "description"} <= set(t["issues"][issue]), f"{taal}: tekst voor {issue}")
    await sel_.async_select_option("uit")
    n = len(hass.services.aanroepen)
    await tijd(hass, 180)
    ok(len(hass.services.aanroepen) == n, "stand Uit: niets naar de controller")
    ok(hass.states.get("select.warmtepomp_kamers_stand").state == "uit", "keuzelijst staat op Uit")
    await sel_.async_select_option("meekijken")
    hass.services.async_remove("esphome", "warmtepomp_esp_kamers")
    await tijd(hass, 65)
    ok((DOMAIN, "controller_niet_gevonden") in ir.ISSUES, "actie weg: waarschuwing controller niet gevonden")
    ok(ir.ISSUES[(DOMAIN, "controller_niet_gevonden")]["plaats"] == {"actie": "esphome.warmtepomp_esp_kamers"}, "met de naam van de actie")
    hass.services.async_register("esphome", "warmtepomp_esp_kamers")
    hass.services.fout = RuntimeError("controller offline")
    await tijd(hass, 65)
    regeling = entry.runtime_data
    ok(regeling.fout == "controller offline" and (DOMAIN, "controller_niet_gevonden") not in ir.ISSUES,
       "fout bij sturen: geen crash, onthouden")
    hass.services.fout = None
    await tijd(hass, 65)
    ok(regeling.fout is None, "daarna weer gestuurd")


async def test_dashboard(hass: HomeAssistant, map_: str) -> None:
    print("Dashboard")
    await tijd(hass, 15)
    pad = Path(map_) / "warmtepomp_kamers.yaml"
    ok(pad.exists(), "warmtepomp_kamers.yaml geschreven")
    d = yaml.safe_load(pad.read_text(encoding="utf-8"))
    kaarten = d["views"][0]["cards"]
    ok(kaarten[0]["entities"] == ["select.warmtepomp_kamers_stand",
                                  "select.warmtepomp_woonkamer_stand",
                                  "sensor.warmtepomp_woonkamer_naar_de_uvr",
                                  "sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling",
                                  "switch.schuur_ketelruimte_warmtepomp_esp_vakantie",
                                  "number.warmtepomp_vakantietemperatuur",
                                  "switch.schuur_ketelruimte_warmtepomp_esp_verwarmen_toegestaan",
                                  "switch.schuur_ketelruimte_warmtepomp_esp_koelvraag"],
       "bovenaan: standen, naar de UVR, kamerregeling, vakantie, vakantietemperatuur, verwarmen, koelvraag")
    ok(kaarten[1]["title"] == "Meldingen" and kaarten[1]["entities"] == [
        "select.warmtepomp_meldingen_stand", "sensor.warmtepomp_meldingen_laatste",
        "button.warmtepomp_meldingen_test", "button.warmtepomp_meldingen_bevestigen"],
       "kaart Meldingen: stand, laatste, test, bevestigen")
    stapels = [k for k in kaarten if k["type"] == "vertical-stack"]
    ok(len(stapels) == 6 and stapels[0]["cards"][0]["entity"] == "climate.warmtepomp_woonkamer",
       "zes kamers met thermostaatkaart, de woonkamer bovenaan")
    ok([f["type"] for f in stapels[0]["cards"][0]["features"]] == ["climate-hvac-modes", "climate-preset-modes"]
       and "cool" in stapels[0]["cards"][0]["features"][0]["hvac_modes"], "woonkamer: standen met koelen en vakantie")
    ok(stapels[1]["cards"][0]["features"][0]["hvac_modes"] == ["auto", "heat", "off"], "andere kamers: auto, heat, off")
    rijen = [r["entity"] for r in stapels[0]["cards"][1]["entities"]]
    ok("number.warmtepomp_woonkamer_comfort" in rijen and "number.warmtepomp_woonkamer_toeslag" in rijen,
       "comfort, laag en toeslag per kamer op het dashboard")
    ok(kaarten[-1]["type"] == "history-graph" and len(kaarten[-1]["entities"]) == 5, "grafiek 48 uur, woonkamersensor één keer")
    tijd_voor = pad.stat().st_mtime_ns
    await warmtepomp.dashboard.async_schrijf_dashboard(hass, hass.config_entries_entry)
    ok(pad.stat().st_mtime_ns == tijd_voor, "zelfde inhoud: niet opnieuw geschreven")
    (HIER.parent / "dashboard" / "kamers_voorbeeld.yaml").write_text(pad.read_text(encoding="utf-8"), encoding="utf-8")


async def test_configureren(hass: HomeAssistant, entry: ConfigEntry) -> None:
    print("Configureren")
    f = cf.WarmtepompOptionsFlow()
    f.hass = hass
    f._entry = entry
    r = await f.async_step_init()
    ok(r["step_id"] == "init", "keuzelijst onderdeel")
    controleer_vertaling("options", "init", r)
    opties = r["data_schema"].schema[next(iter(r["data_schema"].schema))].config["options"]
    ok(opties[4]["label"] == "Groep 4: Kinderkamer", "groep met de naam van de kamer")
    ok([(o["value"], o["label"]) for o in opties[-6:]] == [
        ("meldingen", "Meldingen: welke"), ("telefoon", "Meldingen: naar wie"),
        ("speakers", "Meldingen: speakers en stille uren"), ("energie", "Energiecontract"),
        ("boiler", "Boiler: plan"), ("boiler_controller", "Boiler: controller")],
       "Meldingen en boiler in aparte onderdelen")
    r = await f.async_step_init({"onderdeel": "groep_3"})
    ok(r["step_id"] == "groep_3", "groep 3 openen")
    controleer_vertaling("options", "groep_3", r)
    inv = invoer_uit_schema(r["data_schema"], {"comfort": 17.0, "regelen": False})
    ok(inv["temp"] == "sensor.klimaat_hobbykamer_temperature", "huidige sensor ingevuld")
    r = await f.async_step_groep_3(inv)
    ok(r["type"] == "create_entry", "opgeslagen")
    nieuw = r["data"]
    ok(nieuw["groepen"][2]["comfort"] == 17.0 and nieuw["groepen"][2]["regelen"] is False, "groep 3 gewijzigd")
    ok(nieuw["groepen"][1] == entry.data["groepen"][1] and nieuw["dienst"] == entry.data["dienst"], "de rest blijft")
    for stap in ("controller", "aanwezigheid", "meldingen", "telefoon", "speakers", "energie", "boiler", "boiler_controller"):
        r = await getattr(f, f"async_step_{stap}")()
        controleer_vertaling("options", stap, r)
        r2 = await getattr(f, f"async_step_{stap}")(invoer_uit_schema(r["data_schema"]))
        ok(r2["type"] == "create_entry", f"{stap} opslaan zonder wijziging")

    print("Herladen met de nieuwe instellingen")
    await warmtepomp.async_unload_entry(hass, entry)
    for weg in entry._bij_unload:
        weg()
    entry.options = nieuw
    for st in hass.states.async_all("sensor"):
        if st.entity_id.startswith("sensor.klimaat_"):
            hass.states.async_set(st.entity_id, st.state, st.attributes)  # opnieuw gemeld
    ok(await warmtepomp.async_setup_entry(hass, entry), "opnieuw opgezet")
    hass.config_entries_entry = entry
    ok(hass.states.get("climate.warmtepomp_hobbykamer") is None, "hobbykamer zonder regeling: geen thermostaat")
    await tijd(hass, 4)
    d = laatste(hass)
    ok(d["stand"][2] == 0 and d["doel"][2] == 0.0 and d["temp"][2] == 22.0, "groep 3: stand 0, temperatuur nog wel mee")


async def test_hernoemen(hass: HomeAssistant, map_: str) -> None:
    print("Hernoemen (andere ruimte of naam)")
    reg = er.async_get(hass)
    pad = Path(map_) / "warmtepomp_kamers.yaml"
    for st in hass.states.async_all("sensor"):
        if st.entity_id.startswith("sensor.klimaat_"):
            hass.states.async_set(st.entity_id, st.state, st.attributes)
    reg.async_hernoem("sensor.klimaat_badkamer_temperature", "sensor.badkamer_klimaat_badkamer_temperature")
    hass.states.async_set("sensor.badkamer_klimaat_badkamer_temperature", 18.7, {"device_class": "temperature"})
    await tijd(hass, 4)
    ok(laatste(hass)["temp"][0] == 18.7, "sensor hernoemd: de integratie volgt de nieuwe ID")
    hass.states.async_set("sensor.badkamer_klimaat_badkamer_temperature", 18.9, {"device_class": "temperature"})
    await tijd(hass, 4)
    ok(laatste(hass)["temp"][0] == 18.9, "en reageert op veranderingen van de nieuwe ID")
    await tijd(hass, 6)
    tekst = pad.read_text(encoding="utf-8")
    ok("sensor.badkamer_klimaat_badkamer_temperature" in tekst and "sensor.klimaat_badkamer_temperature" not in tekst,
       "dashboard bijgewerkt met de nieuwe sensor-ID")
    therm = next(e for e in hass.config_entries.entiteiten if e.entity_id == "climate.warmtepomp_badkamer")
    reg.async_hernoem("climate.warmtepomp_badkamer", "climate.badkamer_warmtepomp_badkamer")
    therm.entity_id = "climate.badkamer_warmtepomp_badkamer"
    await tijd(hass, 6)
    tekst = pad.read_text(encoding="utf-8")
    ok("climate.badkamer_warmtepomp_badkamer" in tekst and "climate.warmtepomp_badkamer\n" not in tekst,
       "eigen thermostaat hernoemd: dashboard bijgewerkt")
    f = cf.WarmtepompOptionsFlow()
    f.hass = hass
    f._entry = hass.config_entries_entry
    r = await f.async_step_groep_1()
    inv = invoer_uit_schema(r["data_schema"])
    ok(inv["temp"] == "sensor.badkamer_klimaat_badkamer_temperature", "Configureren toont de nieuwe ID")


def aanroepen(hass: HomeAssistant, domein: str, dienst: str, entity: str = "") -> list:
    return [d for (a, b, d) in hass.services.aanroepen if a == domein and b == dienst and entity in str(d.get("entity_id", ""))]


async def test_woonkamer(hass: HomeAssistant, entry: ConfigEntry) -> None:
    print("Woonkamer: Meekijken")
    st = hass.states.get
    wk = next(e for e in hass.config_entries.entiteiten if e.unique_id.endswith("_g5_thermostaat"))
    wk_id = wk.entity_id
    sel_w = next(e for e in hass.config_entries.entiteiten if e.unique_id.endswith("_stand_woonkamer"))
    gewenst = "number.schuur_ketelruimte_warmtepomp_esp_gewenste_temperatuur_woonkamer"
    gemeten = "number.schuur_ketelruimte_warmtepomp_esp_gemeten_temperatuur_woonkamer"
    koel = "switch.schuur_ketelruimte_warmtepomp_esp_koelvraag"
    verw = "switch.schuur_ketelruimte_warmtepomp_esp_verwarmen_toegestaan"
    for t in hass.states.async_all("sensor"):
        if t.entity_id.startswith("sensor.klimaat_"):
            hass.states.async_set(t.entity_id, t.state, t.attributes)
    n_voor = len(hass.services.aanroepen)
    await tijd(hass, 130)
    uvr = st("sensor.warmtepomp_woonkamer_naar_de_uvr")
    ok(uvr.state == "20.5" and uvr.attributes["nu_op_de_controller"] == 20.0 and uvr.attributes["gelijk"] is False,
       "Meekijken: zou 20,5 sturen, controller heeft 20,0 (van de blueprint), niet gelijk")
    ok(uvr.attributes["gemeten"] == 19.6 and uvr.attributes["verwarmen_toegestaan"] is True, "gemeten 19,6, verwarmen toegestaan")
    ok(not [a for a in hass.services.aanroepen[n_voor:] if a[0] in ("number", "switch")], "Meekijken: niets naar number of switch")
    hass.states.async_set(gewenst, 20.5)
    await tijd(hass, 4)
    ok(st("sensor.warmtepomp_woonkamer_naar_de_uvr").attributes["gelijk"] is True, "blueprint stuurt 20,5: gelijk")
    ok(not [i for i in ir.ISSUES if i[1].startswith("woonkamer")], "oude automatiseringen aan, stand Meekijken: geen waarschuwing")
    hass.states.async_set("automation.warmtepomp_woonkamer", "off", {"friendly_name": "Warmtepomp woonkamer"})
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "woonkamer_niemand"))
    ok(i is not None and i["plaats"]["uitleg"].startswith("Woonkamer staat op Meekijken: Home Assistant stuurt geen"),
       "oude automatisering uit en Meekijken: waarschuwing, de warmtepomp regelt (RAS)")
    wie = st("sensor.warmtepomp_woonkamer_wie_regelt")
    ok(wie.state == "warmtepomp" and wie.attributes["options"] == ["home_assistant", "warmtepomp"]
       and wie.attributes["stand"] == "meekijken", "sensor Woonkamer: wie regelt: warmtepomp (RAS)")
    hass.states.async_set("automation.warmtepomp_woonkamer", "on", {"friendly_name": "Warmtepomp woonkamer"})
    await tijd(hass, 65)
    ok((DOMAIN, "woonkamer_niemand") not in ir.ISSUES, "weer aan: waarschuwing weg")

    print("Woonkamer: Regelen")
    hass.states.async_set(gewenst, 20.0)
    n_voor = len(hass.services.aanroepen)
    await sel_w.async_select_option("regelen")
    await tijd(hass, 4)
    ok(st("select.warmtepomp_woonkamer_stand").state == "regelen", "stand Regelen")
    ok(st(gewenst).state == "20.5" and st(gemeten).state == "19.6", "gewenst 20,5 en gemeten 19,6 naar de controller")
    ok(not [x for x in hass.services.aanroepen[n_voor:] if x[0] == "switch"] and st(verw).state == "on" and st(koel).state == "off",
       "verwarmen aan en koelvraag uit stonden al goed: geen schakelacties")
    i = ir.ISSUES.get((DOMAIN, "woonkamer_oude_automatisering_aan"))
    ok(i is not None and i["plaats"]["automatiseringen"] == "Warmtepomp woonkamer, Warmtepomp thermostaat",
       "Regelen met oude automatiseringen aan: waarschuwing met hun namen")
    for a in ("automation.warmtepomp_woonkamer", "automation.warmtepomp_thermostaat"):
        hass.states.async_set(a, "off", {"friendly_name": a})
    await tijd(hass, 65)
    ok(not [i for i in ir.ISSUES if i[1].startswith("woonkamer")], "oude automatiseringen uit: geen waarschuwing")
    ok(st("sensor.warmtepomp_woonkamer_wie_regelt").state == "home_assistant", "Woonkamer: wie regelt: Home Assistant")
    oud_gewenst = st(gewenst)
    hass.states.async_set(gewenst, "unavailable")
    await tijd(hass, 65)
    wie = st("sensor.warmtepomp_woonkamer_wie_regelt")
    i = ir.ISSUES.get((DOMAIN, "woonkamer_niemand"))
    ok(wie.state == "warmtepomp" and "niet bereikbaar" in wie.attributes["uitleg"] and i is not None
       and "niet bereikbaar" in i["plaats"]["uitleg"], "controller weg: de warmtepomp regelt (RAS), sensor meteen en reparatie")
    hass.states.async_set(gewenst, oud_gewenst.state, oud_gewenst.attributes)
    await tijd(hass, 65)
    ok(st("sensor.warmtepomp_woonkamer_wie_regelt").state == "home_assistant"
       and (DOMAIN, "woonkamer_niemand") not in ir.ISSUES, "controller terug: Home Assistant regelt weer")
    n = len(aanroepen(hass, "number", "set_value", "gewenste"))
    await tijd(hass, 120)
    ok(len(aanroepen(hass, "number", "set_value", "gewenste")) == n, "gewenst alleen als hij verandert")
    n = len(aanroepen(hass, "number", "set_value", "gemeten"))
    await tijd(hass, 300)
    ok(len(aanroepen(hass, "number", "set_value", "gemeten")) == n + 1, "gemeten minstens elke 5 minuten")
    hass.states.async_set("sensor.klimaat_woonkamer_temperature", 19.8, {"device_class": "temperature"})
    await tijd(hass, 4)
    ok(st(gemeten).state == "19.8", "nieuwe meting meteen door")

    print("Woonkamer: koelen")
    await wk.async_set_hvac_mode("cool")
    await tijd(hass, 4)
    ok(st(koel).state == "on" and st(verw).state == "off", "Koelen: koelvraag aan, verwarmen uit")
    ok(st(wk_id).state == "cool" and "koelen" in st(wk_id).attributes["reden"], "thermostaat op koelen")
    await tijd(hass, 65)
    ok(st(wk_id).state == "cool", "blijft op koelen (eigen schakelactie niet als wijziging van buiten gezien)")
    hass.states.async_set(koel, "off")  # iemand zet koelvraag uit op de controllerpagina
    await tijd(hass, 4)
    ok(st(wk_id).state == "auto" and st(verw).state == "on", "koelvraag van buiten uit: woonkamer terug op auto, verwarmen aan")
    hass.states.async_set(koel, "on")
    await tijd(hass, 4)
    ok(st(wk_id).state == "cool", "koelvraag van buiten aan: woonkamer op koelen")
    await wk.async_set_temperature(temperature=21.0)
    await tijd(hass, 4)
    ok(st(wk_id).state == "heat" and st(koel).state == "off" and st(gewenst).state == "21.0",
       "draaien tijdens koelen: Handmatig 21, koelvraag uit (zoals de oude thermostaat)")
    await wk.async_set_hvac_mode("auto")

    print("Woonkamer: vakantie en instellingen")
    await wk.async_set_preset_mode("vakantie")
    await tijd(hass, 4)
    ok(st("switch.schuur_ketelruimte_warmtepomp_esp_vakantie").state == "on", "voorinstelling Vakantie zet de schakelaar aan")
    ok(st(wk_id).attributes["preset_mode"] == "vakantie" and st(gewenst).state == "15.0", "vakantie: 15 naar de UVR")
    await wk.async_set_temperature(temperature=16.0)
    await tijd(hass, 4)
    ok(st(gewenst).state == "16.0" and st(wk_id).state == "auto", "draaien op vakantie: vakantietemperatuur 16, stand blijft")
    ok(entry.options["vakantie_temp"] == 16.0 and st("number.warmtepomp_vakantietemperatuur").state == "16.0",
       "vakantietemperatuur bewaard in de instellingen")
    await wk.async_set_preset_mode("geen")
    await tijd(hass, 4)
    ok(st("switch.schuur_ketelruimte_warmtepomp_esp_vakantie").state == "off" and st(gewenst).state == "20.5",
       "vakantie uit: terug naar 20,5")
    comfort = next(e for e in hass.config_entries.entiteiten if e.unique_id.endswith("_g5_comfort"))
    await comfort.async_set_native_value(20.0)
    await tijd(hass, 4)
    ok(st(gewenst).state == "21.0" and entry.options["groepen"][4]["comfort"] == 20.0,
       "comfort woonkamer 20 op het dashboard: 21 met toeslag, bewaard")
    ok(st("number.warmtepomp_woonkamer_comfort").state == "20.0", "getal toont 20")
    await wk.async_turn_off()
    await tijd(hass, 4)
    ok(st(gewenst).state == "15.0", "woonkamer uit: 15 naar de UVR (de bodemtemperatuur, minimaal 15)")
    await wk.async_turn_on()
    await tijd(hass, 4)

    print("Woonkamer: controller weg of onvolledig")
    hass.states.async_set(gewenst, "unavailable")
    n = len(hass.services.aanroepen)
    await tijd(hass, 65)
    ok(not [a for a in hass.services.aanroepen[n:] if a[0] in ("number", "switch")], "controller onbereikbaar: niets sturen")
    hass.states.async_set(gewenst, 21.0)
    hass.states.async_remove(gemeten)
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "woonkamer_controller_onvolledig"))
    ok(i is not None and "gemeten" in i["plaats"]["ontbreekt"], "entiteit van de controller weg: waarschuwing")
    hass.states.async_set(gemeten, 19.8)
    await tijd(hass, 65)
    ok((DOMAIN, "woonkamer_controller_onvolledig") not in ir.ISSUES, "terug: waarschuwing weg")
    await sel_w.async_select_option("meekijken")
    for a in ("automation.warmtepomp_woonkamer", "automation.warmtepomp_thermostaat"):
        hass.states.async_set(a, "on", {"friendly_name": a})
    await tijd(hass, 65)
    for issue in ("woonkamer_oude_automatisering_aan", "woonkamer_niemand", "woonkamer_controller_onvolledig"):
        for taal, t in (("nl", NL), ("en", EN)):
            ok(issue in t["issues"], f"{taal}: tekst voor {issue}")


def meldingen(hass: HomeAssistant, van: int = 0) -> list:
    return [(a, b, d) for (a, b, d) in hass.services.aanroepen[van:] if a in ("persistent_notification", "notify")]


async def test_vakantie(hass: HomeAssistant, entry: ConfigEntry) -> None:
    print("Vakantie voor het hele huis")
    st = hass.states.get
    vak = "switch.schuur_ketelruimte_warmtepomp_esp_vakantie"
    thermo = {e.entity_id: e for e in hass.config_entries.entiteiten if e.entity_id.startswith("climate.")}
    ok(all(st(t).attributes["preset_modes"] == ["geen", "vakantie"] for t in thermo), "elke thermostaat heeft de voorinstelling Vakantie")
    bad = thermo["climate.warmtepomp_badkamer"]
    slaap = thermo["climate.warmtepomp_slaapkamer"]
    await slaap.async_set_hvac_mode("heat")
    await slaap.async_set_temperature(temperature=17.0)
    await tijd(hass, 4)
    voor = {t: st(t).state for t in thermo}
    n = len(hass.services.aanroepen)
    await bad.async_set_preset_mode("vakantie")
    await tijd(hass, 4)
    ok(st(vak).state == "on", "Vakantie op de badkamer: de schakelaar van de controller gaat aan")
    ok(all(st(t).attributes["preset_mode"] == "vakantie" for t in thermo), "alle thermostaten tonen Vakantie")
    ok({t: st(t).state for t in thermo} == voor, "de standen van de kamers blijven bewaard")
    m = meldingen(hass, n)
    ok(len(m) == 2 and m[0][0] == "persistent_notification" and m[1][:2] == ("notify", "mobile_app_pixel"),
       "melding in Home Assistant en op de telefoon")
    ok("16 °C" in m[1][2]["message"] and m[1][2]["title"] == "Warmtepomp: vakantie aan", f"melding noemt de vakantietemperatuur: {m[1][2]['message']}")
    ok(laatste(hass)["doel"][0] == 16.0 and laatste(hass)["doel"][1] == 16.0, "alle kamers op 16")
    n = len(hass.services.aanroepen)
    await thermo["climate.warmtepomp_kinderkamer"].async_set_hvac_mode("auto")
    await tijd(hass, 4)
    ok(st(vak).state == "off", "stand kiezen op een andere thermostaat: vakantie uit voor het hele huis")
    ok(st("climate.warmtepomp_slaapkamer").state == "heat" and st("climate.warmtepomp_slaapkamer").attributes["temperature"] == 17.0,
       "slaapkamer weer op Heat 17, zoals voor de vakantie")
    ok(st("climate.warmtepomp_badkamer").state == "auto" and all(st(t).attributes["preset_mode"] == "geen" for t in thermo),
       "badkamer weer op Auto, overal voorinstelling Geen")
    m = meldingen(hass, n)
    ok(len(m) == 2 and m[1][2]["title"] == "Warmtepomp: vakantie uit", "melding vakantie uit")
    n = len(hass.services.aanroepen)
    hass.states.async_set(vak, "on")  # op de controllerwebsite aangezet
    await tijd(hass, 4)
    ok(len(meldingen(hass, n)) == 2 and all(st(t).attributes["preset_mode"] == "vakantie" for t in thermo),
       "vakantie van buiten aan: ook een melding, thermostaten volgen")
    await slaap.async_set_preset_mode("geen")
    await tijd(hass, 4)
    ok(st(vak).state == "off", "voorinstelling Geen op de slaapkamer: vakantie uit")
    await slaap.async_set_hvac_mode("auto")
    n = len(hass.services.aanroepen)
    hass.states.async_set(vak, "unavailable")
    hass.states.async_set(vak, "off")
    await tijd(hass, 4)
    ok(not meldingen(hass, n), "controller even weg en terug: geen melding")


def ent(hass: HomeAssistant, eind: str):
    return next(e for e in hass.config_entries.entiteiten if e.unique_id.endswith(eind))


async def tijd_vers(hass: HomeAssistant, seconden: float) -> None:
    """Tijd laten lopen terwijl de klimaatsensoren elk uur iets melden (zoals echt)."""
    while seconden > 0:
        stap = min(seconden, 3600)
        for st in hass.states.async_all("sensor"):
            if "klimaat" in st.entity_id:
                hass.states.async_set(st.entity_id, st.state, st.attributes)
        await tijd(hass, stap)
        seconden -= stap


async def tot_lokaal(hass: HomeAssistant, uur: int, minuut: int = 0) -> None:
    nu = dt_util.now()
    doel = nu.replace(hour=uur, minute=minuut, second=0, microsecond=0)
    if doel <= nu:
        doel += timedelta(days=1)
    await tijd_vers(hass, (doel - nu).total_seconds())


def soort(hass: HomeAssistant, van: int, domein: str, dienst: str = "") -> list:
    return [d for (a, b, d) in hass.services.aanroepen[van:] if a == domein and (not dienst or b == dienst)]


async def herlaad(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Zoals een herstart: de entiteiten krijgen hun laatste toestand terug (RestoreEntity)."""
    for e in hass.config_entries.entiteiten:
        OPGESLAGEN[e.entity_id] = hass.states.get(e.entity_id)
    await warmtepomp.async_unload_entry(hass, entry)
    for weg in entry._bij_unload:
        weg()
    entry._bij_unload.clear()
    ok(await warmtepomp.async_setup_entry(hass, entry), "opnieuw opgezet")


async def test_meldingen(hass: HomeAssistant, entry: ConfigEntry) -> None:
    print("Meldingen: Meekijken")
    st = hass.states.get
    tekst = "sensor.schuur_ketelruimte_warmtepomp_esp_melding"
    actief = "binary_sensor.schuur_ketelruimte_warmtepomp_esp_melding_actief"
    bew_w, bew_h = "binary_sensor.beweging_woonkamer", "binary_sensor.beweging_hobbykamer"
    laatst = "sensor.warmtepomp_meldingen_laatste"
    m = entry.runtime_data.meldingen
    ok(st("select.warmtepomp_meldingen_stand").state == "meekijken", "Meldingen: stand Meekijken")
    hass.states.async_set(bew_w, "off", {"device_class": "motion"})
    hass.states.async_set(bew_h, "off", {"device_class": "motion"})
    await tot_lokaal(hass, 14)
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Hoge druk")
    await tijd(hass, 1)
    ok(st(laatst).state == "Storing warmtepomp: Hoge druk" and st(laatst).attributes["verstuurd"] == "alleen getoond (Meekijken)",
       "storing in Meekijken: alleen in de sensor Meldingen: laatste")
    ok(not meldingen(hass, n) and not soort(hass, n, "tts"), "Meekijken: niets verstuurd (de oude automatisering doet dat)")
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    ok(st(laatst).state == "Warmtepomp: opgelost" and st(laatst).attributes["tekst"] == "Hoge druk is weg.", "opgelost getoond")

    print("Meldingen: Regelen")
    await ent(hass, "_stand_meldingen").async_select_option("regelen")
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "meldingen_oude_automatisering_aan"))
    ok(i is not None and i["plaats"]["automatiseringen"] == "Warmtepomp meldingen", "Regelen met oude automatisering aan: waarschuwing")
    hass.states.async_set("automation.warmtepomp_meldingen", "off", {"friendly_name": "Warmtepomp meldingen"})
    await tijd(hass, 65)
    ok(not [x for x in ir.ISSUES if x[1].startswith("meldingen")], "oude automatisering uit: geen waarschuwing")
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Hoge druk")
    await tijd(hass, 1)
    c = soort(hass, n, "persistent_notification", "create")
    ok(len(c) == 1 and c[0]["notification_id"] == "warmtepomp_melding" and c[0]["title"] == "Storing warmtepomp: Hoge druk"
       and c[0]["message"].startswith("Controleer de doorstroming van de afgifte"), "storing in Home Assistant, met advies")
    t = soort(hass, n, "notify", "mobile_app_pixel")
    ok(len(t) == 1 and t[0]["data"]["priority"] == "high" and t[0]["data"]["channel"] == "Warmtepomp storing"
       and t[0]["data"]["tag"] == "warmtepomp", "storing met voorrang naar de telefoon")
    ok(not soort(hass, n, "tts"), "niemand in huis gezien: de speakers wachten")
    ok(len(m.wachtrij) == 1 and m.wachtrij[0]["speakers"] == [1, 2, 3], "drie speakers in de wachtrij")
    ok(len(st(laatst).attributes["wachtend"]) == 1 and "media_player.hobbykamer" in st(laatst).attributes["wachtend"][0],
       "sensor toont wat wacht")
    hass.states.async_set(bew_w, "on", {"device_class": "motion"})
    await tijd(hass, 1)
    s = soort(hass, n, "tts", "speak")
    ok(len(s) == 1 and s[0]["media_player_entity_id"] == ["media_player.woonkamer", "media_player.slaapkamer"]
       and s[0]["entity_id"] == "tts.google_translate_en_com" and s[0]["language"] == "nl"
       and s[0]["message"].startswith("Storing warmtepomp: Hoge druk. Controleer"),
       "beweging in de woonkamer: woonkamer en slaapkamer (zonder eigen sensor) spreken")
    ok(m.wachtrij[0]["speakers"] == [3], "de hobbykamer wacht nog op beweging daar")
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    ok(soort(hass, n, "persistent_notification", "dismiss") == [{"notification_id": "warmtepomp_melding"}]
       and soort(hass, n, "notify")[0]["title"] == "Warmtepomp: opgelost", "opgelost: melding weg, bericht op de telefoon")
    ok(not m.wachtrij, "opgelost: de hobbykamer hoeft niets meer te zeggen")
    hass.states.async_set(bew_h, "on", {"device_class": "motion"})
    await tijd(hass, 1)
    ok(not soort(hass, n, "tts"), "beweging in de hobbykamer: stil, want opgelost")
    hass.states.async_set(bew_h, "off", {"device_class": "motion"})
    hass.states.async_set(bew_w, "off", {"device_class": "motion"})

    print("Meldingen: stille uren en 's ochtends")
    await tot_lokaal(hass, 23)
    hass.states.async_set(bew_w, "on", {"device_class": "motion"})
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Lage druk")
    await tijd(hass, 1)
    ok(len(soort(hass, n, "notify")) == 1 and not soort(hass, n, "tts"), "23:00: telefoon wel, speakers stil (ook met beweging)")
    ok(st(laatst).attributes["stille_uren_nu"] is True, "sensor: stille uren nu")
    hass.states.async_set(bew_w, "off", {"device_class": "motion"})
    await tot_lokaal(hass, 7, 31)
    ok(not soort(hass, n, "tts"), "07:31 zonder beweging: nog steeds stil")
    hass.states.async_set(bew_h, "on", {"device_class": "motion"})
    await tijd(hass, 1)
    s = soort(hass, n, "tts")
    ok(len(s) == 1 and s[0]["media_player_entity_id"] == ["media_player.slaapkamer", "media_player.hobbykamer"],
       "opgestaan, beweging in de hobbykamer: hobbykamer en slaapkamer spreken, woonkamer wacht")
    ok(m.wachtrij[0]["speakers"] == [1], "de woonkamer wacht op beweging daar")

    print("Meldingen: herstart en controller even weg")
    n = len(hass.services.aanroepen)
    await herlaad(hass, entry)
    m = entry.runtime_data.meldingen
    ok(len(m.wachtrij) == 1 and m.wachtrij[0]["speakers"] == [1] and m.wachtrij[0]["naam"] == "Lage druk",
       "na een herstart wacht de woonkamer nog steeds")
    ok(st(laatst).state == "Storing warmtepomp: Lage druk", "laatste melding na herstart nog te zien")
    hass.states.async_set(tekst, "unavailable")
    hass.states.async_set(tekst, "Lage druk")
    await tijd(hass, 1)
    ok(not meldingen(hass, n) and len(m.wachtrij) == 1, "controller even weg met dezelfde storing: geen nieuwe melding, wachtrij blijft")
    await ent(hass, "_bevestigen").async_press()
    ok(soort(hass, n, "button", "press") == [{"entity_id": "button.schuur_ketelruimte_warmtepomp_esp_melding_bevestigen"}]
       and not m.wachtrij, "Meldingen: bevestigen: wachtrij leeg en de controller bevestigt (buzzer stil)")
    hass.states.async_set(bew_h, "off", {"device_class": "motion"})
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)

    print("Meldingen: controller offline")
    n = len(hass.services.aanroepen)
    hass.states.async_set(actief, "unavailable")
    await tijd(hass, 4 * 60)
    ok(not meldingen(hass, n), "4 minuten weg: nog geen melding")
    await tijd(hass, 70)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: controller offline" and "5 minuten" in t[0]["message"], "5 minuten weg: melding")
    ok(len(m.wachtrij) == 1 and m.wachtrij[0]["sleutel"] == "offline", "ook voor de speakers")
    hass.states.async_set(actief, "off", {"device_class": "problem"})
    await tijd(hass, 1)
    t = soort(hass, n, "notify")
    ok(t[-1]["title"] == "Warmtepomp: controller weer online" and not m.wachtrij, "terug: melding, en niets meer uitspreken")
    n = len(hass.services.aanroepen)
    hass.states.async_set(actief, "unavailable")
    await tijd(hass, 60)
    hass.states.async_set(actief, "off", {"device_class": "problem"})
    await tijd(hass, 6 * 60)
    ok(not meldingen(hass, n), "maar een minuut weg: geen melding")

    print("Meldingen: kamers")
    bat = "sensor.klimaat_slaapkamer_battery"
    n = len(hass.services.aanroepen)
    hass.states.async_set(bat, 12, {"device_class": "battery"})
    await tijd(hass, 65)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: batterij Slaapkamer bijna leeg" and "12 %" in t[0]["message"]
       and t[0]["data"]["tag"] == "warmtepomp_batterij_sensor_klimaat_slaapkamer_temperature",
       "batterij 12 %: melding (batterij gevonden bij de sensor)")
    ok(not soort(hass, n, "tts"), "kamermeldingen niet op de speakers")
    hass.states.async_set(bat, 20, {"device_class": "battery"})
    await tijd(hass, 65)
    ok(len(soort(hass, n, "notify")) == 1, "20 %: nog niet weer goed (pas boven 25 %)")
    hass.states.async_set(bat, 100, {"device_class": "battery"})
    await tijd(hass, 65)
    ok(soort(hass, n, "notify")[-1]["title"] == "Warmtepomp: batterij Slaapkamer weer goed"
       and soort(hass, n, "persistent_notification", "dismiss")[-1]["notification_id"] == "warmtepomp_batterij_sensor_klimaat_slaapkamer_temperature",
       "nieuwe batterij: weer goed, melding weg")
    vocht = "sensor.klimaat_badkamer_humidity"
    n = len(hass.services.aanroepen)
    hass.states.async_set(vocht, 90, {"device_class": "humidity"})
    await tijd_vers(hass, 20 * 60)
    ok(not meldingen(hass, n), "vocht 90 % in de badkamer, 20 minuten: nog niets")
    await tijd_vers(hass, 11 * 60)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: vocht Badkamer te hoog" and "90 %" in t[0]["message"] and "85 %" in t[0]["message"],
       "na een half uur boven de grens van 85 %: melding")
    hass.states.async_set(vocht, 82, {"device_class": "humidity"})
    await tijd(hass, 65)
    ok(len(soort(hass, n, "notify")) == 1, "82 %: nog niet weer normaal (pas onder 80 %)")
    hass.states.async_set(vocht, 70, {"device_class": "humidity"})
    await tijd(hass, 65)
    ok(soort(hass, n, "notify")[-1]["title"] == "Warmtepomp: vocht Badkamer weer normaal", "70 %: weer normaal")
    wt = "sensor.klimaat_woonkamer_temperature"
    n = len(hass.services.aanroepen)
    hass.states.async_set(wt, "unavailable", {"device_class": "temperature"})
    await tijd_vers(hass, 10 * 60)
    ok(not meldingen(hass, n), "woonkamersensor 10 minuten weg: nog niets")
    await tijd_vers(hass, 6 * 60)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: sensor Woonkamer en Keuken weg",
       "15 minuten weg: één melding voor woonkamer en keuken (dezelfde sensor)")
    hass.states.async_set(wt, 19.5, {"device_class": "temperature"})
    await tijd(hass, 65)
    ok(soort(hass, n, "notify")[-1]["title"] == "Warmtepomp: sensor Woonkamer en Keuken terug", "sensor terug")
    # Te koud staat standaard uit
    bt = "sensor.badkamer_klimaat_badkamer_temperature"
    n = len(hass.services.aanroepen)
    hass.states.async_set(bt, 16.0, {"device_class": "temperature"})
    await tijd_vers(hass, 3 * 3600 + 120)
    ok(not meldingen(hass, n), "3 uur te koud, maar die melding staat uit: niets")
    m.cfg["melding_soorten"] = m.cfg["melding_soorten"] + ["kamer_koud"]
    hass.states.async_set(bt, 18.5, {"device_class": "temperature"})
    await tijd(hass, 65)
    hass.states.async_set(bt, 16.0, {"device_class": "temperature"})
    await tijd_vers(hass, 3 * 3600 + 120)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: Badkamer te koud" and "16 °C" in t[0]["message"] and "19 °C" in t[0]["message"],
       "te koud aangezet: na 3 uur 16 °C bij 19 °C gevraagd een melding")
    hass.states.async_set(bt, 18.5, {"device_class": "temperature"})
    await tijd(hass, 65)
    ok(soort(hass, n, "notify")[-1]["title"] == "Warmtepomp: Badkamer weer op temperatuur", "weer op temperatuur")
    m.cfg["melding_soorten"] = ["controller", "kamer_sensor", "vakantie"]
    n = len(hass.services.aanroepen)
    hass.states.async_set(vocht, 95, {"device_class": "humidity"})
    await tijd_vers(hass, 40 * 60)
    ok(not meldingen(hass, n), "vocht uitgezet bij welke meldingen: niets")
    hass.states.async_set(vocht, 70, {"device_class": "humidity"})
    await tijd(hass, 65)
    m.cfg["melding_soorten"] = ["controller", "kamer_sensor", "kamer_vocht", "vakantie"]
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Klep reageert niet: Badkamer")
    await tijd(hass, 1)
    t = soort(hass, n, "notify")
    ok(len(t) == 1 and t[0]["title"] == "Warmtepomp: klep reageert niet" and t[0]["message"].startswith("Badkamer:")
       and not soort(hass, n, "tts"), "klep reageert niet (van de controller): melding, niet uitgesproken")
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    ok(soort(hass, n, "notify")[-1]["title"] == "Warmtepomp: klep weer goed", "klep weer goed")
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Kamersensor weg: Badkamer")
    await tijd(hass, 1)
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    ok(not meldingen(hass, n), "kamersensor weg van de controller: niet dubbel (de integratie meldt dat zelf)")

    print("Meldingen: persoon 1 en een oude telefoon 2")
    ok(m.eid(m.cfg.get("persoon_1")) == "person.robert" and not m.cfg.get("melding") and [(nr, naam, d) for nr, naam, d, _s in m.telefoons()][:1]
       == [(1, "Robert", ["mobile_app_pixel"])], "persoon 1: Robert (vast nummer), naar zijn telefoon met de app (via device_trackers)")
    hass.services.async_register("notify", "mobile_app_partner")
    m.cfg["melding_2"] = "mobile_app_partner"
    m.cfg["melding_soorten_2"] = ["controller", "vakantie"]

    def telefoons(van: int) -> list:
        return [(b, d["title"]) for (a, b, d) in hass.services.aanroepen[van:] if a == "notify"]

    n = len(hass.services.aanroepen)
    hass.states.async_set(bat, 10, {"device_class": "battery"})
    await tijd(hass, 65)
    ok(telefoons(n) == [("mobile_app_pixel", "Warmtepomp: batterij Slaapkamer bijna leeg")],
       "batterij: alleen naar telefoon 1 (telefoon 2 wil alleen storingen en vakantie)")
    ok(st(laatst).attributes["verstuurd"] == "dashboard, Robert", "sensor: verstuurd naar dashboard en Robert")
    hass.states.async_set(bat, 100, {"device_class": "battery"})
    await tijd(hass, 65)
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Hoge druk")
    await tijd(hass, 1)
    ok([b for b, _t in telefoons(n)] == ["mobile_app_pixel", "mobile_app_partner"], "storing naar beide telefoons")
    ok(st(laatst).attributes["verstuurd"].startswith("dashboard, Robert, telefoon 2"), "sensor: naar Robert en de oude telefoon 2")
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    ok([x for x in telefoons(n) if x[1] == "Warmtepomp: opgelost"] == [
        ("mobile_app_pixel", "Warmtepomp: opgelost"), ("mobile_app_partner", "Warmtepomp: opgelost")],
       "opgelost naar dezelfde telefoons")
    n = len(hass.services.aanroepen)
    await ent(hass, "_testmelding").async_press()
    ok([b for b, _t in telefoons(n)] == ["mobile_app_pixel", "mobile_app_partner"], "testmelding naar beide telefoons")
    hass.services.async_remove("notify", "mobile_app_partner")
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "meldingen_telefoon_2_onbekend"))
    ok(i is not None and i["plaats"] == {"dienst": "notify.mobile_app_partner", "telefoon": "2"}, "telefoon 2 weg: eigen waarschuwing")
    m.cfg["melding_2"] = None
    await tijd(hass, 65)
    ok((DOMAIN, "meldingen_telefoon_2_onbekend") not in ir.ISSUES, "telefoon 2 leeggemaakt: waarschuwing weg")

    print("Meldingen: nieuwe telefoon en Niet naar deze apparaten")
    reg = er.async_get(hass)
    for naam, uid in (("Robert nieuw", "nieuw"), ("Tablet muur", "tablet")):
        app = ConfigEntry(f"app_{uid}", {"device_name": naam}, title=naam)
        app.domain = "mobile_app"
        hass.config_entries.andere[app.entry_id] = app
        reg.async_get_or_create("device_tracker", "mobile_app", f"{uid}-tracker", f"device_tracker.{uid}", config_entry_id=app.entry_id)
        hass.services.async_register("notify", f"mobile_app_{slug(naam)}")
    pr = hass.states.get("person.robert")
    hass.states.async_set("person.robert", pr.state, {**pr.attributes, "device_trackers": [
        *pr.attributes["device_trackers"], "device_tracker.nieuw", "device_tracker.tablet"]})
    n = len(hass.services.aanroepen)
    await ent(hass, "_testmelding").async_press()
    ok([b for b, _t in telefoons(n)] == ["mobile_app_pixel", "mobile_app_robert_nieuw", "mobile_app_tablet_muur"],
       "nieuwe telefoon en tablet bij de persoon: krijgen het vanzelf")
    m.cfg["niet_naar"] = ["mobile_app_tablet_muur"]
    n = len(hass.services.aanroepen)
    await ent(hass, "_testmelding").async_press()
    ok([b for b, _t in telefoons(n)] == ["mobile_app_pixel", "mobile_app_robert_nieuw"], "Niet naar: de tablet krijgt niets")
    hass.states.async_set("person.robert", pr.state, dict(pr.attributes))
    m.cfg["niet_naar"] = []

    print("Meldingen: test, telefoon en stand Uit")
    n = len(hass.services.aanroepen)
    await ent(hass, "_testmelding").async_press()
    ok(soort(hass, n, "persistent_notification", "create")[0]["notification_id"] == "warmtepomp_test"
       and soort(hass, n, "notify")[0]["title"] == "Warmtepomp: testmelding"
       and soort(hass, n, "tts")[0]["media_player_entity_id"] == ["media_player.woonkamer", "media_player.slaapkamer", "media_player.hobbykamer"],
       "testmelding: Home Assistant, telefoon en meteen alle speakers")
    hass.services.async_remove("notify", "mobile_app_pixel")
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "meldingen_persoon_geen_app"))
    ok(i is not None and i["plaats"] == {"persoon": "person.robert", "nr": "1"}, "telefoon van persoon 1 weg: waarschuwing met de persoon")
    ok((DOMAIN, "meldingen_telefoon_onbekend") not in ir.ISSUES, "geen oude telefoon-waarschuwing als er een persoon is")
    hass.services.async_register("notify", "mobile_app_pixel")
    await tijd(hass, 65)
    ok((DOMAIN, "meldingen_persoon_geen_app") not in ir.ISSUES, "telefoon terug: waarschuwing weg")
    await ent(hass, "_stand_meldingen").async_select_option("uit")
    n = len(hass.services.aanroepen)
    hass.states.async_set(tekst, "Hoge druk")
    await tijd(hass, 65)
    ok(not meldingen(hass, n) and not soort(hass, n, "tts") and not m.wachtrij, "stand Uit: niets")
    hass.states.async_set(tekst, "Geen")
    await tijd(hass, 1)
    i = ir.ISSUES.get((DOMAIN, "meldingen_niemand"))
    ok(i is not None and i["plaats"] == {"stand": "Uit"}, "Uit en oude automatisering uit: waarschuwing niemand")
    await ent(hass, "_stand_meldingen").async_select_option("meekijken")
    hass.states.async_set("automation.warmtepomp_meldingen", "on", {"friendly_name": "Warmtepomp meldingen"})
    await tijd(hass, 65)
    ok(not [x for x in ir.ISSUES if x[1].startswith("meldingen")], "terug op Meekijken met de oude automatisering: geen waarschuwing")
    for issue in ("meldingen_oude_automatisering_aan", "meldingen_niemand", "meldingen_telefoon_onbekend",
                  "meldingen_telefoon_2_onbekend", "meldingen_persoon_geen_app", "meldingen_persoon_2_geen_app"):
        for taal, tt in (("nl", NL), ("en", EN)):
            ok(issue in tt["issues"] and {"title", "description"} <= set(tt["issues"][issue]), f"{taal}: tekst voor {issue}")


async def test_boiler(hass: HomeAssistant, entry: ConfigEntry, map_: str) -> None:
    print("Boiler: Meekijken")
    st = hass.states.get
    P = "schuur_ketelruimte_warmtepomp_esp_"
    b = entry.runtime_data.boiler
    b.cfg["melding_soorten"] = ["controller", "kamer_sensor", "kamer_vocht", "vakantie", "boiler", "boilerplan"]
    plan = "sensor.warmtepomp_boiler_plan"
    ok(st("select.warmtepomp_boiler_stand").state == "meekijken", "Boiler: stand Meekijken")
    ok(st(plan) is not None and st(plan).state.startswith("Vannacht"), "na de start staat er al een plan")

    def zet(van: int) -> list:
        return [(d["entity_id"].split(P)[-1], d["value"]) for (a, s, d) in hass.services.aanroepen[van:]
                if a == "number" and s == "set_value" and P in d["entity_id"]]

    def berichten(van: int) -> list:
        return [d["title"] for (a, s, d) in hass.services.aanroepen[van:] if a == "notify"]

    hass.states.async_set(f"sensor.{P}boiler_s6", 41.0, {"device_class": "temperature"})
    hass.states.async_set("sensor.energy_production_tomorrow", 3.1)
    await tot_lokaal(hass, 16, 30)
    n = len(hass.services.aanroepen)
    await tijd_vers(hass, 40 * 60)
    ok(not zet(n), "Meekijken: niets op de controller gezet")
    # I3c: 29 min + 3,1 min per graad van 39 (41 min 2 zakken tot het laden) tot 48 = 57 min
    ok(st(plan).state == "Vannacht 23:00-23:57" and st(plan).attributes["grens"] == 45.0
       and st(plan).attributes["laadduur"] == 57 and st(plan).attributes["doel"] == 48.0
       and "57 min, tot ongeveer 48 °C" in st(plan).attributes["tekst"],
       "plan: vannacht 23:00-23:57 (57 min tot ongeveer 48 °C), onder 45 °C")
    m = [d for (a, s, d) in hass.services.aanroepen[n:] if a == "notify" and "boilerplan" in d["title"]]
    ok(len(m) == 1 and m[0]["title"] == "Warmtepomp: boilerplan (meekijken)" and "anders dan de integratie" in m[0]["message"]
       and "3,1 kWh" in m[0]["message"], "na de avondcheck: melding boilerplan, met het verschil met de controller")
    ok(st(plan).attributes["gelijk"] is False, "sensor: niet gelijk (de controller heeft nog 02:00)")
    wie = "sensor.warmtepomp_boiler_wie_regelt"
    ok(st(wie).state == "controller" and st(wie).attributes["uitleg"].startswith("Boiler staat op Meekijken")
       and st(wie).attributes["options"] == ["home_assistant", "controller", "warmtepomp"],
       "Boiler: wie regelt: de controller (Meekijken)")

    print("Boiler: Regelen")
    await ent(hass, "_stand_boiler").async_select_option("regelen")
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "boiler_oude_automatisering_aan"))
    ok(i is not None and i["plaats"]["automatiseringen"] == "Warmtepomp boiler", "Regelen met oude automatisering aan: waarschuwing")
    hass.states.async_set("automation.warmtepomp_boiler", "off", {"friendly_name": "Warmtepomp boiler"})
    await tijd(hass, 65)
    ok(not [x for x in ir.ISSUES if x[1].startswith("boiler")], "oude automatisering uit: geen waarschuwing")
    ok(st(wie).state == "home_assistant", "Boiler: wie regelt: Home Assistant")
    hass.states.async_set(f"switch.{P}boiler_regelen_door_esp", "off")
    await tijd(hass, 65)
    i = ir.ISSUES.get((DOMAIN, "boiler_niemand"))
    ok(st(wie).state == "warmtepomp" and i is not None and i["plaats"]["wie"] == "de warmtepomp regelt de boiler (tijdprogramma)"
       and "Boiler regelen door ESP staat uit" in i["plaats"]["uitleg"],
       "Boiler regelen door ESP uit: de warmtepomp regelt (tijdprogramma), sensor en reparatie")
    hass.states.async_set(f"switch.{P}boiler_regelen_door_esp", "on")
    await tijd(hass, 65)
    ok(st(wie).state == "home_assistant" and (DOMAIN, "boiler_niemand") not in ir.ISSUES, "weer aan: Home Assistant regelt")
    await tot_lokaal(hass, 16, 40)
    n = len(hass.services.aanroepen)
    await tijd_vers(hass, 10 * 60)
    ok(sorted(zet(n)) == [("nachtladen_tot", 0.0), ("nachtladen_van", 23.0)],
       "16:45: venster 23:00 tot 00:00 op de controller (grens stond al op 45)")
    ok(st(plan).attributes["gelijk"] is True, "nu gelijk")
    # De controller laadt niet: controle achteraf
    await tot_lokaal(hass, 0, 40)
    t = berichten(n)
    ok("Warmtepomp: boiler vannacht niet geladen" in t, "00:35: niet geladen terwijl het gepland stond: melding")
    m = [d for (a, s, d) in hass.services.aanroepen[n:] if a == "notify" and d["title"] == "Warmtepomp: boiler vannacht niet geladen"]
    ok("Wat ik nu doe" in m[0]["message"] and "Wat ik leer" in m[0]["message"], "de melding zegt wat hij doet en wat hij leert")
    ok(str(st("sensor.warmtepomp_boiler_leerpunten").state) == "1", "één leerpunt")

    print("Boiler: minuten per graad leren")
    geladen = f"binary_sensor.{P}boiler_wordt_geladen"
    s6_id = f"sensor.{P}boiler_s6"

    async def lading(start: float, eind: float, minuten: int, uur: int = 23) -> None:
        await tot_lokaal(hass, uur, 0)
        hass.states.async_set(s6_id, start, {"device_class": "temperature"})
        hass.states.async_set(geladen, "on")
        await tijd(hass, minuten * 60)
        hass.states.async_set(s6_id, eind, {"device_class": "temperature"})
        hass.states.async_set(geladen, "off")
        await tijd(hass, 60)

    for _ in range(2):
        await lading(43.0, 52.0, 60)  # 9 graden in 60 min (zou 3,4 per graad zijn)
    ok(b.min_per_graad() == 3.1, "pas na 3 laadbeurten van minstens 5 graden: eerst 3,1 min per graad")
    for a, e, m in ((41.2, 51.9, 63), (33.8, 48.6, 74), (34.0, 52.0, 85)):  # de laadbeurten van december 2026
        await lading(a, e, m)
    ok(abs(b.min_per_graad() - 3.18) < 0.01 and len(b.laadbeurten) == 5, "5 laadbeurten: geleerd 3,18 min per graad (middelste)")
    ok(b.laadduur(35.0) == 29 + round(3.18 * 15) and b.laadduur(None) == 70,
       "boiler 35 °C: 29 + 3,18 x 15 graden (tot 48, 2 graden zakken) = 77 min; onbekend: 70")
    ok(not b.bewaking(), "nachtladingen tot 48,6 en 52: bewaking niet nodig")

    print("Boiler: bewaking, twee keer te kort")
    n = len(hass.services.aanroepen)
    await lading(36.0, 45.0, 60)
    ok("Warmtepomp: boiler twee keer te kort geladen" not in berichten(n), "één nachtlading tot 45 °C: niet erg, geen melding")
    await lading(37.0, 45.5, 60)
    ok(b.bewaking() and "Warmtepomp: boiler twee keer te kort geladen" in berichten(n),
       "twee nachtladingen op rij onder 46 °C: melding, en de bewaking staat aan")
    m = [d for (a, s_, d) in hass.services.aanroepen[n:] if a == "notify" and "twee keer te kort" in d["title"]]
    ok("tot 52 °C" in m[0]["message"], "de melding zegt: de volgende tot 52 °C")
    hass.states.async_set(s6_id, 40.0, {"device_class": "temperature"})
    await tot_lokaal(hass, 16, 50)
    duur52 = 29 + round(b.min_per_graad() * 14)
    ok(st(plan).attributes["doel"] == 52.0 and st(plan).attributes["bewaking"] is True
       and st(plan).attributes["laadduur"] == duur52 and "Bewaking" in st(plan).attributes["tekst"],
       f"plan: bewaking, vannacht tot 52 °C ({duur52} min)")
    await lading(38.0, 51.0, 80)
    ok(not b.bewaking(), "nachtlading tot 51 °C: bewaking weer uit")
    await lading(45.0, 52.0, 40, uur=13)
    ok(b.laadbeurten[-1]["waarom"] == "overdag" and not b.bewaking(), "een lading overdag telt niet voor de bewaking")
    hass.states.async_set(s6_id, 41.0, {"device_class": "temperature"})

    print("Boiler: wachten op de zon")
    hass.states.async_set(f"sensor.{P}boiler_s6", 43.0, {"device_class": "temperature"})
    hass.states.async_set("sensor.energy_production_tomorrow", 14.2)
    await tot_lokaal(hass, 16, 40)
    n = len(hass.services.aanroepen)
    await tijd_vers(hass, 10 * 60)
    ok(("avondcheck_s_nachts_laden_onder", 40.0) in zet(n) and "Wacht op de zon" in st(plan).attributes["tekst"]
       and st(plan).state == "Vannacht niet nodig", "morgen 14,2 kWh en boiler 43 °C: grens 40, wachten op de zon")
    await tot_lokaal(hass, 6, 5)
    ok(("avondcheck_s_nachts_laden_onder", 45.0) in zet(n), "06:00: grens terug naar 45")
    hass.states.async_set(f"sensor.{P}boiler_s6", 39.0, {"device_class": "temperature"})
    await tot_lokaal(hass, 16, 35)
    t = berichten(n)
    ok("Warmtepomp: zon viel tegen" in t and b.zon_factor == 0.1 and b.zon_drempel == 11.0,
       "16:30: zon viel tegen, boiler 39 °C: melding, en voortaan pas wachten vanaf 11 kWh")
    hass.states.async_set("sensor.energy_production_tomorrow", 10.5)
    await tot_lokaal(hass, 16, 50)
    ok("Wacht op de zon" not in st(plan).attributes["tekst"], "10,5 kWh is nu niet meer genoeg (drempel 11)")
    b._misser("geen_lading", "Warmtepomp: boiler vannacht niet geladen", "Test.", "test.")
    b._misser("geen_lading", "Warmtepomp: boiler vannacht niet geladen", "Test.", "test.")
    n = len(hass.services.aanroepen)
    b._misser("geen_lading", "Warmtepomp: boiler vannacht niet geladen", "Test.", "test.")
    await tijd(hass, 1)
    ok("Warmtepomp: boiler, dit wordt een patroon" in berichten(n), "3 keer in een week dezelfde misser: melding patroon")
    await ent(hass, "_leerpunten_wissen").async_press()
    ok(b.zon_factor == 0 and not b.leerpunten and str(st("sensor.warmtepomp_boiler_leerpunten").state) == "0",
       "Boiler: leerpunten wissen: alles terug")

    print("Boiler: wat is het goedkoopst")
    ok(warmtepomp_boiler.startgrens_kw(0.30, 0.15, 0.05, 3.0) == 1.8, "dag 0,30, nacht 0,15, terug 0,05: vanaf 1,8 kW zon")
    ok(warmtepomp_boiler.startgrens_kw(0.28, 0.26, 0.05, 3.0) == 0.6, "nacht bijna even duur: al bij weinig zon (0,6 kW)")
    ok(warmtepomp_boiler.startgrens_kw(0.25, 0.25, 0.30, 3.0) is None, "terugleveren duurder dan kopen: geen advies")
    b.cfg.update({"prijs_normaal": 0.28, "prijs_dal": 0.26, "terugleververgoeding": 0.05, "dal_weekend": False})
    await tot_lokaal(hass, 16, 50)
    ok(st(plan).attributes["startgrens_zon"] == 1.5, "nacht bijna even duur (0,6 kW): toch nooit onder 1,5 kW starten")
    b.cfg.update({"prijs_normaal": 0.30, "prijs_dal": 0.15, "terugleververgoeding": 0.05, "dal_weekend": False})
    hass.states.async_set(f"sensor.{P}boiler_s6", 41.0, {"device_class": "temperature"})
    await tot_lokaal(hass, 16, 50)
    ok(st(plan).attributes["startgrens_zon"] == 1.8 and "Daltarief" in st(plan).attributes["tekst"],
       "met prijzen: startgrens zonneladen 1,8 kW (3 kW laden)")
    n = len(hass.services.aanroepen)
    await tot_lokaal(hass, 6, 5)
    ok(("zonneladen_start_bij_teruglevering", 1.8) in zet(n), "06:00: startgrens 1,8 kW op de controller")

    print("Boiler: dynamisch en negatieve prijs")

    def prijzen(data):
        dag = date.fromisoformat(data["date"])
        uit = []
        for kw in range(96):
            begin = datetime.combine(dag, datetime.min.time(), dt_util.DEFAULT_TIME_ZONE) + timedelta(minutes=15 * kw)
            prijs = -20.0 if begin.hour in (2, 3) else 120.0  # euro per MWh
            uit.append({"start": begin.isoformat(), "end": (begin + timedelta(minutes=15)).isoformat(), "price": prijs})
        return {"NL": uit}

    hass.services.async_register("nordpool", "get_prices_for_date", prijzen)
    b.cfg.update({"contract": "dynamisch", "nordpool_entry": "np1", "nordpool_opslag": 0.0})
    hass.states.async_set("sensor.energy_production_tomorrow", 2.0)
    await tot_lokaal(hass, 16, 50)
    ok(st(plan).state == "Vannacht 02:00-03:10" and st(plan).attributes["grens"] == 50.0
       and "Negatieve prijs" in st(plan).attributes["tekst"], "dynamisch: goedkoopste blok 02:00 met negatieve prijs, laden tot 50 °C (venster tot 52 °C: 70 min)")
    b.cfg.update({"contract": "variabel"})

    print("Boiler: weekend overdag (12:20) en opruimhulp")
    b.cfg.update({"weekend_overdag": True, "optie_opruimhulp": True})
    hass.states.async_set(f"sensor.{P}boiler_s6", 42.0, {"device_class": "temperature"})
    await tot_lokaal(hass, 9, 0)
    while dt_util.now().isoweekday() != 5:
        await tot_lokaal(hass, 9, 0)
    await tot_lokaal(hass, 16, 50)
    ok("Wacht op het weekend: morgen om 12:20 één keer laden als de zon het niet deed" in st(plan).attributes["tekst"]
       and st(plan).state == "Vannacht niet nodig", "vrijdag, boiler 42 °C: wacht op het weekend, morgen om 12:20 laden")
    n = len(hass.services.aanroepen)
    await tot_lokaal(hass, 12, 0)
    ok(not soort(hass, n, "button", "press"), "zaterdag tot 12:00: niets ingedrukt")
    await tot_lokaal(hass, 12, 25)
    knop = soort(hass, n, "button", "press")
    ok(len(knop) == 1 and knop[0]["entity_id"] == f"button.{P}boiler_een_keer_laden"
       and "één keer laden: boiler was 42 °C" in st(plan).attributes["weekend"],
       "zaterdag 12:20, boiler 42 °C (onder 45): één keer laden")
    hass.states.async_set(f"sensor.{P}boiler_s6", 51.0, {"device_class": "temperature"})
    n = len(hass.services.aanroepen)
    await tot_lokaal(hass, 13, 0)
    ok(not soort(hass, n, "button", "press"), "geen tweede keer op dezelfde dag")
    await tot_lokaal(hass, 12, 25)
    ok(dt_util.now().isoweekday() == 7 and not soort(hass, n, "button", "press")
       and "niet nodig: boiler 51 °C" in st(plan).attributes["weekend"], "zondag 12:20, boiler 51 °C: niet nodig")
    hass.states.async_set(f"sensor.{P}boiler_s6", 40.0, {"device_class": "temperature"})
    await tot_lokaal(hass, 12, 25)
    ok(dt_util.now().isoweekday() == 1 and not soort(hass, n, "button", "press"), "maandag 12:20: niets (alleen weekend)")
    await ent(hass, "_stand_boiler").async_select_option("meekijken")
    while dt_util.now().isoweekday() != 6:
        await tot_lokaal(hass, 9, 0)
    n = len(hass.services.aanroepen)
    await tot_lokaal(hass, 12, 25)
    ok(not soort(hass, n, "button", "press") and "meekijken" in st(plan).attributes["weekend"],
       "meekijken: niet drukken, wel laten zien wat hij zou doen")
    await ent(hass, "_stand_boiler").async_select_option("regelen")
    os.makedirs(os.path.join(map_, "packages"), exist_ok=True)
    open(os.path.join(map_, "packages", "warmtepomp_boiler.yaml"), "w").close()
    await tijd(hass, 16 * 60)
    i = ir.ISSUES.get((DOMAIN, "opruimen"))
    ok(i is not None and "automatisering Warmtepomp boiler" in i["plaats"]["lijst"]
       and "packages/warmtepomp_boiler.yaml" in i["plaats"]["lijst"], "opruimhulp: oude automatisering en package kunnen weg")
    for issue in ("boiler_oude_automatisering_aan", "boiler_niemand", "boiler_controller_onvolledig", "opruimen"):
        for taal, tt in (("nl", NL), ("en", EN)):
            ok(issue in tt["issues"], f"{taal}: tekst voor {issue}")
    d = maak_dashboard(["select.a"], [], None, ["select.warmtepomp_boiler_stand", f"sensor.{P}boiler_s6"], f"sensor.{P}boiler_s6")
    kaart = d["views"][0]["cards"][1]
    ok(kaart["type"] == "vertical-stack" and kaart["cards"][0]["title"] == "Boiler"
       and kaart["cards"][1]["hours_to_show"] == 48, "boilerkaart met grafiek van 48 uur")


async def test_migratie(hass: HomeAssistant) -> None:
    print("Van 0.1.0 naar 0.1.1")
    oud = {"dienst": "warmtepomp_esp_kamers", "kamerregeling": "sensor.schuur_ketelruimte_warmtepomp_esp_kamerregeling",
           "vakantie": "switch.schuur_ketelruimte_warmtepomp_esp_vakantie", "personen": ["person.robert"],
           "bewegingen": [], "groepen": [{"regelen": True, "naam": "Slaapkamer", "temp": "sensor.klimaat_slaapkamer_temperature",
                                         "vocht": "sensor.klimaat_slaapkamer_humidity", "schema": None}]}
    entry = ConfigEntry("e2", oud, minor_version=1)
    ok(await warmtepomp.async_migrate_entry(hass, entry), "migratie gelukt")
    reg = er.async_get(hass)
    ok(entry.minor_version == 6 and "." not in entry.data["groepen"][0]["temp"]
       and er.async_resolve_entity_id(reg, entry.data["groepen"][0]["temp"]) == "sensor.klimaat_slaapkamer_temperature",
       "entity-ID's omgezet naar vaste nummers")
    ok(entry.data["groepen"][0]["schema"] is None and entry.data["dienst"] == "warmtepomp_esp_kamers", "de rest blijft")
    ok(er.async_resolve_entity_id(reg, entry.data["gewenst"]) == "number.schuur_ketelruimte_warmtepomp_esp_gewenste_temperatuur_woonkamer"
       and er.async_resolve_entity_id(reg, entry.data["koelvraag"]) == "switch.schuur_ketelruimte_warmtepomp_esp_koelvraag"
       and entry.data["stand_woonkamer"] == "meekijken" and entry.data["woonkamer_groep"] == 5,
       "0.2.0: controller-entiteiten voor de woonkamer gevonden, stand Meekijken")
    ok(er.async_resolve_entity_id(reg, entry.data["controller_melding"]) == "sensor.schuur_ketelruimte_warmtepomp_esp_melding"
       and entry.data["stand_meldingen"] == "meekijken" and entry.data["melding_soorten"][0] == "controller"
       and entry.data["stil_van"] == "22:00:00",
       "0.3.0: meldingen erbij, stand Meekijken, stille uren")
    ok(er.async_resolve_entity_id(reg, entry.data["persoon_1"]) == "person.robert" and not entry.data.get("melding"),
       "persoon 1 voorgesteld: de enige met de app")
    entry = ConfigEntry("e3", {**oud, "personen": []}, options={"dienst": "warmtepomp_esp_kamers", "groepen": oud["groepen"]}, minor_version=2)
    ok(await warmtepomp.async_migrate_entry(hass, entry), "migratie vanaf 0.1.1 gelukt")
    ok(entry.minor_version == 6 and "gemeten" in entry.options and "gemeten" in entry.data, "ook de opties aangevuld")
    entry = ConfigEntry("e4", {**oud, "melding": "mobile_app_oude_telefoon"}, minor_version=3)
    ok(await warmtepomp.async_migrate_entry(hass, entry), "migratie vanaf 0.2.x gelukt")
    ok(entry.data["melding"] == "mobile_app_oude_telefoon" and entry.data["stand_meldingen"] == "meekijken"
       and not entry.data.get("persoon_1"), "de gekozen telefoon blijft (niemand heeft hem): geen persoon erbij")
    entry = ConfigEntry("e5", {**oud, "melding_soorten": ["controller"], "melding_soorten_1": ["controller", "vakantie"]},
                        minor_version=4)
    ok(await warmtepomp.async_migrate_entry(hass, entry), "migratie vanaf 0.3.x gelukt")
    ok(entry.minor_version == 6 and entry.data["stand_boiler"] == "meekijken" and entry.data["contract"] == "variabel"
       and entry.data["melding_soorten"] == ["controller", "boiler", "boilerplan"]
       and entry.data["melding_soorten_1"] == ["controller", "vakantie", "boiler", "boilerplan"]
       and er.async_resolve_entity_id(reg, entry.data["boiler_s6"]) == "sensor.schuur_ketelruimte_warmtepomp_esp_boiler_s6",
       "0.4.0: boiler erbij (Meekijken), boilerplan aan voor telefoon 1, controller-entiteiten gevonden")
    print("Van 0.5 naar 0.6: telefoon naar persoon")
    entry = ConfigEntry("e6", {**oud, "melding": "mobile_app_pixel", "melding_2": "mobile_app_onbekend"}, minor_version=5)
    ok(await warmtepomp.async_migrate_entry(hass, entry), "migratie vanaf 0.5 gelukt")
    ok(entry.minor_version == 6 and er.async_resolve_entity_id(reg, entry.data["persoon_1"]) == "person.robert"
       and entry.data["melding"] is None and entry.data["niet_naar"] == [],
       "de telefoon van Robert: nu persoon 1 (Robert), telefoon leeg")
    ok(not entry.data.get("persoon_2") and entry.data["melding_2"] == "mobile_app_onbekend",
       "telefoon 2 hoort bij niemand: die blijft gewoon werken")


# ------------------------------------------------------------------ P1: pagina
SELECTOR_SOORT = {"NumberSelector": "number", "EntitySelector": "entity", "SelectSelector": "select",
                  "TextSelector": "text", "BooleanSelector": "boolean", "TimeSelector": "time"}


def _json(v):
    return json.loads(json.dumps(v, default=str))


def serialiseer(schema: vol.Schema) -> list:
    """Zoals Home Assistant een formulier naar de browser stuurt (voluptuous_serialize + selectors)."""
    from homeassistant.helpers import selector as hsel  # noqa: PLC0415
    uit = []
    for sleutel, waarde in schema.schema.items():
        item = {"name": str(sleutel.schema)}
        item["required" if isinstance(sleutel, vol.Required) else "optional"] = True
        if sleutel.default is not vol.UNDEFINED:
            item["default"] = _json(sleutel.default())
        if getattr(sleutel, "description", None):
            item["description"] = _json(sleutel.description)
        if isinstance(waarde, hsel.Selector):
            cfg = _json(waarde.config)
            if "filter" in cfg:
                cfg["filter"] = [{k: (v if isinstance(v, list) else [v]) for k, v in f.items()}
                                 for f in (cfg["filter"] if isinstance(cfg["filter"], list) else [cfg["filter"]])]
            item["selector"] = {SELECTOR_SOORT[type(waarde).__name__]: cfg}
        uit.append(item)
    return uit


def plat(d: dict, voor: str = "") -> dict:
    uit = {}
    for k, v in d.items():
        if isinstance(v, dict):
            uit.update(plat(v, f"{voor}{k}."))
        else:
            uit[f"{voor}{k}"] = v
    return uit


class NepVerbinding:
    def __init__(self, beheerder: bool) -> None:
        self.user = type("Gebruiker", (), {"is_admin": beheerder})()
        self.resultaten: list = []

    def send_result(self, msg_id, resultaat) -> None:
        self.resultaten.append((msg_id, resultaat))


async def test_paneel(hass: HomeAssistant, entry: ConfigEntry, map_: str) -> None:
    print("P1: pagina in de zijbalk")
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415
    from warmtepomp import paneel  # noqa: PLC0415

    panelen = hass.data.get("frontend_panels", {})
    p = panelen.get("warmtepomp")
    ok(p is not None and p["sidebar_title"] == "Warmtepomp" and p["sidebar_icon"] == "mdi:heat-pump"
       and p["webcomponent_name"] == "warmtepomp-paneel" and not p["require_admin"] and not p["embed_iframe"],
       "pagina Warmtepomp in de zijbalk, voor iedereen, geen iframe")
    ok(re.fullmatch(r"/warmtepomp_paneel/warmtepomp-paneel\.js\?v=[0-9a-f]{10}", p["module_url"]) is not None,
       "het script met een vingerafdruk (nieuwe versie = browser laadt opnieuw)")
    manifest = json.loads((HIER.parent / "custom_components/warmtepomp/manifest.json").read_text(encoding="utf-8"))
    ok(p["config"]["versie"] == manifest["version"], f"versie {manifest['version']} op de pagina")
    ok({"frontend", "http", "panel_custom", "websocket_api"} <= set(manifest["dependencies"]), "afhankelijkheden in het manifest")
    statisch = hass.http.statisch.get("/warmtepomp_paneel")
    ok(statisch is not None and Path(statisch.path).is_dir()
       and (Path(statisch.path) / "warmtepomp-paneel.js").is_file() and (Path(statisch.path) / "wp-kop.woff").is_file(),
       "de map met het script en het lettertype wordt geserveerd")
    ok("warmtepomp/overzicht" in hass.data.get("websocket_api", {}), "websocket-commando warmtepomp/overzicht")

    print("P1: herladen en opnieuw opzetten laat de pagina staan")
    await herlaad(hass, entry)
    ok(len([k for k in hass.data["frontend_panels"] if k == "warmtepomp"]) == 1, "nog steeds één pagina, geen fout")

    print("P1: overzicht voor de pagina")
    hass.config_entries.nep_entries = {DOMAIN: [entry]}
    reg = er.async_get(hass)
    apparaat = dr.async_get(hass).nep_apparaat(name="Warmtepomp controller", configuration_url="http://192.168.1.192")
    P = "schuur_ketelruimte_warmtepomp_esp_"
    for eid in (f"sensor.{P}boiler_s6", f"binary_sensor.{P}boiler_wordt_geladen", f"sensor.{P}melding"):
        reg.async_get(eid).device_id = apparaat.id
    reg.async_get_or_create("sensor", "esphome", "abc-sensor-aanvoer_s4", f"sensor.{P}aanvoer_s4", device_id=apparaat.id)
    hass.states.async_set(f"sensor.{P}aanvoer_s4", 39.5, {"device_class": "temperature"})
    handler = hass.data["websocket_api"]["warmtepomp/overzicht"]
    verb = NepVerbinding(beheerder=True)
    handler(hass, verb, {"id": 7, "type": "warmtepomp/overzicht"})
    msg_id, o = verb.resultaten[-1]
    ok(msg_id == 7 and o["entry_id"] == entry.entry_id and o["beheerder"] is True, "antwoord op het juiste bericht")
    ok(o["eigen"].get("stand_boiler") == "select.warmtepomp_boiler_stand"
       and o["eigen"].get("boiler_plan") == "sensor.warmtepomp_boiler_plan" and o["eigen"].get("testmelding")
       and o["eigen"].get("naar_de_uvr") and o["eigen"].get("g5_thermostaat") == "climate.warmtepomp_woonkamer",
       "eigen entiteiten op sleutel (stand, plan, knoppen, naar de UVR)")
    ok(len(o["kamers"]) == 6 and o["kamers"][4]["naam"] == "Woonkamer"
       and o["kamers"][4]["thermostaat"] == "climate.warmtepomp_woonkamer" and o["kamers"][4]["doel"] == "sensor.warmtepomp_woonkamer_doel_nu"
       and o["kamers"][4]["temp"] == "sensor.klimaat_woonkamer_temperature"
       and o["kamers"][4]["vocht"] == "sensor.klimaat_woonkamer_humidity", "zes kamers met thermostaat en sensoren")
    ok(all(k["thermostaat"] == o["eigen"].get(f"g{k['nr']}_thermostaat") for k in o["kamers"])
       and o["woonkamer_groep"] == 5, "elke kamer zijn eigen thermostaat; woonkamer is groep 5")
    ok(sorted(o["controller"]) == sorted([f"sensor.{P}boiler_s6", f"binary_sensor.{P}boiler_wordt_geladen",
                                          f"sensor.{P}melding", f"sensor.{P}aanvoer_s4"])
       and o["controller_url"] == "http://192.168.1.192", "alle entiteiten van het apparaat van de controller, met de website")
    verb2 = NepVerbinding(beheerder=False)
    handler(hass, verb2, {"id": 8, "type": "warmtepomp/overzicht"})
    ok(verb2.resultaten[-1][1]["beheerder"] is False, "geen beheerder: dat weet de pagina ook")
    hass.config_entries.nep_entries = {DOMAIN: []}
    handler(hass, verb2, {"id": 9, "type": "warmtepomp/overzicht"})
    ok(verb2.resultaten[-1][1]["entry_id"] is None, "integratie (nog) niet gestart: leeg antwoord")
    hass.config_entries.nep_entries = {DOMAIN: [entry]}

    # Gegevens voor de browsertest (tests_paneel/): de echte formulieren en vertalingen.
    if os.environ.get("PANEEL_DATA"):
        f = cf.WarmtepompOptionsFlow()
        f.hass = hass
        f._entry = entry
        r = await f.async_step_init()
        stappen = {"init": {"type": "form", "flow_id": "f1", "step_id": "init",
                            "data_schema": serialiseer(r["data_schema"]), "errors": {}, "description_placeholders": None}}
        for opt in r["data_schema"].schema[next(iter(r["data_schema"].schema))].config["options"]:
            r2 = await f.async_step_init({"onderdeel": opt["value"]})
            stappen[opt["value"]] = {"type": "form", "flow_id": "f1", "step_id": r2["step_id"],
                                     "data_schema": serialiseer(r2["data_schema"]), "errors": r2.get("errors") or {},
                                     "description_placeholders": r2.get("description_placeholders")}
        toestanden = {st.entity_id: {"entity_id": st.entity_id, "state": str(st.state), "attributes": _json(dict(st.attributes)),
                                     "last_changed": st.last_changed.isoformat(), "last_updated": st.last_updated.isoformat()}
                      for st in hass.states.async_all()}
        vert = {f"component.warmtepomp.{k}": v for k, v in plat({"options": NL["options"], "selector": NL.get("selector", {})}).items()}
        Path(os.environ["PANEEL_DATA"]).write_text(json.dumps(
            {"overzicht": o, "stappen": stappen, "toestanden": toestanden, "vertalingen": vert,
             "paneel": {"config": p["config"]}}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("   gegevens voor de browsertest geschreven")

    print("P1: integratie verwijderen haalt de pagina weg")
    await warmtepomp.async_remove_entry(hass, entry)
    ok("warmtepomp" not in hass.data["frontend_panels"], "pagina weg uit de zijbalk")
    await paneel.async_paneel(hass)
    ok("warmtepomp" in hass.data["frontend_panels"], "weer toevoegen kan (de map en het commando blijven één keer)")


async def main() -> None:
    with tempfile.TemporaryDirectory() as map_:
        hass = maak_hass(map_)
        data = await test_wizard(hass)
        entry = await test_regeling(hass, data, map_)
        hass.config_entries_entry = entry
        await test_stand_en_reparaties(hass, entry)
        await test_dashboard(hass, map_)
        await test_configureren(hass, entry)
        await test_woonkamer(hass, entry)
        await test_vakantie(hass, entry)
        await test_hernoemen(hass, map_)
        await test_meldingen(hass, hass.config_entries_entry)
        await test_boiler(hass, hass.config_entries_entry, map_)
        await test_paneel(hass, hass.config_entries_entry, map_)
        await test_migratie(hass)
    ok(NL == EN, "en.json gelijk aan nl.json (Nederlandse namen, dus Nederlandse entity_id's)")
    print(f"\n{TELLER[0]} controles. ALLES OK")


if __name__ == "__main__":
    asyncio.run(main())
