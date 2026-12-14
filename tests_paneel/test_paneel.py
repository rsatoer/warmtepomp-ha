"""Browsertest van de pagina in de zijbalk (P1), met een nagemaakte Home Assistant.

Draaien: python3 tests_paneel/test_paneel.py  (Playwright met Chromium nodig)
Maakt eerst _data.json met de integratietest (echte formulieren en vertalingen),
start dan een kleine webserver en klikt de pagina door. Schermafdrukken in
tests_paneel/afdrukken/. Eindigt met ALLES OK.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

HIER = Path(__file__).resolve().parent
REPO = HIER.parent
AFDRUK = HIER / "afdrukken"
TELLER = [0]


def ok(voorwaarde, tekst):
    TELLER[0] += 1
    if not voorwaarde:
        raise AssertionError(tekst)
    print(f"  ok  {tekst}")


def opgeslagen(page):
    """Het laatste formulier dat naar de integratie ging (niet het kiezen van een onderdeel)."""
    for a in reversed(page.evaluate("window.__api")):
        if a["method"] == "POST" and "/flow/" in a["path"] and a["body"] and "onderdeel" not in a["body"]:
            return a["body"]
    return {}


def maak_data():
    env = dict(os.environ, PANEEL_DATA=str(HIER / "_data.json"))
    r = subprocess.run([sys.executable, str(REPO / "tests_integratie/test_integratie.py")], env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("integratietest faalde")


class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    maak_data()
    AFDRUK.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=str(REPO)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    basis = f"http://127.0.0.1:{server.server_address[1]}/tests_paneel/harness.html"
    fouten = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for breedte, hoogte, naam in ((1280, 900, "breed"), (390, 844, "smal")):
            page = browser.new_page(viewport={"width": breedte, "height": hoogte}, device_scale_factor=1)
            page.on("console", lambda m: fouten.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: fouten.append(str(e)))
            page.goto(basis)
            page.wait_for_function("window.__klaar === true")
            page.wait_for_selector("warmtepomp-paneel >> text=Standen")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(300)
            print(f"Overzicht ({naam})")
            tekst = page.evaluate("() => [...document.querySelector('warmtepomp-paneel').shadowRoot.children].map((c) => c.innerText || '').join('\\n')")
            for woord in ("WARMTEPOMP", "Buiten (S5)", "39,5", "Compressor aan, verwarmt", "Kamers", "Woonkamer",
                          "Vannacht 23:00-23:57", "Minuten per graad", "2,8", "Controller-website openen",
                          "9 u 30 min", "Regelt op", "woning", "Warmtepomp regelt (RAS)", "Home Assistant regelt",
                          "Meekijken: alleen tonen wat Home Assistant zou sturen", "Regelen: elke avond het plan op de controller",
                          "Geen stelmotoren: alle groepen open"):
                ok(woord in tekst, f"{naam}: '{woord}' op de pagina")
            ok("Warmtepomp: sensor Kinderkamer terug" not in tekst and "Testmelding" not in tekst,
               f"{naam}: de laatste melding staat niet meer op het overzicht (die staat bij Instellingen)")
            ok("Uit: niets. Meekijken" not in tekst, f"{naam}: geen algemene zin meer onder de standen")
            kleuren = page.evaluate("""() => { const r = document.querySelector('warmtepomp-paneel').shadowRoot;
                return [...r.querySelectorAll('.wie')].map((w) => w.dataset.wie + ':' + w.querySelector('.stip').className)
                  .concat([...r.querySelectorAll('.lijst li')].map((li) => li.querySelector('.naam').innerText + ':' + li.querySelector('.stip').className)); }""")
            ok("woonkamer_wie_regelt:stip fout" in kleuren and "boiler_wie_regelt:stip ok" in kleuren,
               f"{naam}: wie regelt: woonkamer rood (warmtepomp), boiler groen (Home Assistant)")
            ok("Regelt op:stip ok" in kleuren and "Verdeler:stip ok" in kleuren and not [k for k in kleuren if k.endswith("stip ")],
               f"{naam}: Regelt op en Verdeler groen, geen grijze lampjes ({kleuren})")
            page.screenshot(path=str(AFDRUK / f"overzicht_{naam}.png"), full_page=False)
            hoog = page.evaluate("() => { const el = document.querySelector('warmtepomp-paneel'); return el.scrollHeight; }")
            page.set_viewport_size({"width": breedte, "height": min(hoog, 3000)})
            page.screenshot(path=str(AFDRUK / f"overzicht_{naam}_heel.png"))
            page.set_viewport_size({"width": breedte, "height": hoogte})
            if naam == "smal":
                ok(page.locator("warmtepomp-paneel .menuknop").is_visible(), "smal: menuknop zichtbaar")
                page.locator("warmtepomp-paneel .menuknop").click()
                ok(page.evaluate("window.__menu") == 1, "menuknop opent de zijbalk van HA")
                page.close()
                continue
            ok(not page.locator("warmtepomp-paneel .menuknop").is_visible(), "breed: geen menuknop")

            print("Standen en knoppen")
            page.locator("warmtepomp-paneel .stand >> nth=3 >> button >> text=Regelen").click()
            page.wait_for_timeout(200)
            d = page.evaluate("window.__diensten")
            ok(d[-1]["domain"] == "select" and d[-1]["data"]["option"] == "regelen"
               and d[-1]["data"]["entity_id"].endswith("boiler_stand"), "Boiler op Regelen: select.select_option")
            ok(page.locator("warmtepomp-paneel .stand >> nth=3 >> button[aria-pressed=true]").inner_text() == "Regelen",
               "de knop Regelen staat aan")
            page.locator("warmtepomp-paneel .stand >> nth=1 >> button >> text=Uit").click()
            page.wait_for_timeout(200)
            ok(page.locator("warmtepomp-paneel .stand >> nth=1 >> .uitleg").inner_text().startswith("Uit: Home Assistant stuurt niets"),
               "Woonkamer op Uit: de zin past zich aan")
            page.locator("warmtepomp-paneel .stand >> nth=1 >> button >> text=Meekijken").click()
            page.wait_for_timeout(200)
            page.locator("warmtepomp-paneel button >> text=Weekschema").click()
            ok(page.evaluate("window.__info") == "schedule.warmtepomp_comfort" and page.evaluate("window.__infoView") == "settings",
               "Woonkamer: knop Weekschema opent de instellingen (editor) van het schema")
            knop = page.locator("warmtepomp-paneel button >> text=Boiler één keer laden")
            knop.click()
            ok(page.locator("warmtepomp-paneel button >> text=Nog een keer tikken").count() == 1, "één keer laden: eerst bevestigen")
            ok(not any(x["domain"] == "button" for x in page.evaluate("window.__diensten")), "nog niets ingedrukt")
            page.locator("warmtepomp-paneel button >> text=Nog een keer tikken").click()
            page.wait_for_timeout(100)
            d = page.evaluate("window.__diensten")
            ok(d[-1] == {"domain": "button", "service": "press", "data": {"entity_id": "button.schuur_ketelruimte_warmtepomp_esp_boiler_een_keer_laden"}},
               "tweede tik: button.press op de controller")
            page.locator("warmtepomp-paneel tbody tr >> nth=4").click()
            ok(page.evaluate("window.__info") == "climate.warmtepomp_woonkamer", "klik op een kamer: het venster van HA")

            print("Instellingen")
            page.locator("warmtepomp-paneel nav button >> text=Instellingen").click()
            page.wait_for_selector("warmtepomp-paneel .deel")
            tekst = page.locator("warmtepomp-paneel main").inner_text()
            for woord in ("Algemeen", "Controller", "Groep 4: Kinderkamer", "Meldingen: naar wie", "Boiler: plan", "Energiecontract",
                          "Laatste melding", "Warmtepomp: sensor Kinderkamer terug", "42 min geleden"):
                ok(woord in tekst, f"instellingen: '{woord}'")
            volgorde = page.evaluate("""() => [...document.querySelector('warmtepomp-paneel').shadowRoot.querySelectorAll('main h3, main #meldingenblok, main .delen')]
                .map((e) => e.tagName === 'H3' ? e.innerText : e.id || 'tegels')""")
            i = volgorde.index("Meldingen")
            ok(volgorde[i + 1:i + 3] == ["meldingenblok", "tegels"], f"de laatste melding staat boven de tegels van Meldingen ({volgorde})")
            page.screenshot(path=str(AFDRUK / "instellingen.png"))
            page.locator("warmtepomp-paneel #meldingenblok button >> text=Testmelding").click()
            page.wait_for_timeout(100)
            d = page.evaluate("window.__diensten")
            ok(d[-1]["domain"] == "button" and d[-1]["data"]["entity_id"] == "button.warmtepomp_meldingen_test", "Testmelding vanaf Instellingen")
            ok(page.locator("warmtepomp-paneel .deel").count() > 5, "na de knop: de instellingen staan er nog (niet het overzicht)")
            page.locator("warmtepomp-paneel .deel >> text=Boiler: plan").click()
            page.wait_for_selector("warmtepomp-paneel #formulier")
            tekst = page.locator("warmtepomp-paneel main").inner_text()
            ok("Nachtvenster plannen tot" in tekst and "Weekend: één keer laden om" in tekst, "boiler: velden met hun Nederlandse naam")
            ok(page.locator("warmtepomp-paneel input[data-naam=weekend_om]").input_value() == "12:20", "tijd 12:20 ingevuld")
            ok(page.locator("warmtepomp-paneel input[data-naam=doel_plan]").input_value() == "48", "doel 48 ingevuld")
            page.screenshot(path=str(AFDRUK / "boiler.png"), full_page=False)
            page.locator("warmtepomp-paneel input[data-naam=grens_wacht]").fill("47")
            page.locator("warmtepomp-paneel button >> text=Opslaan").click()
            page.wait_for_selector("warmtepomp-paneel .veld.heeftfout")
            ok("De wachtgrens moet lager zijn dan de normale grens." in page.locator("warmtepomp-paneel main").inner_text(),
               "fout van de integratie bij het veld, in het Nederlands")
            page.locator("warmtepomp-paneel .veld.heeftfout").scroll_into_view_if_needed()
            page.screenshot(path=str(AFDRUK / "boiler_fout.png"))
            page.locator("warmtepomp-paneel input[data-naam=grens_wacht]").fill("40")
            page.locator("warmtepomp-paneel input[data-naam=weekend_om]").fill("12:35")
            page.locator("warmtepomp-paneel button >> text=Opslaan").click()
            page.wait_for_selector("warmtepomp-paneel .goed")
            laatste = opgeslagen(page)
            ok(laatste["grens_wacht"] == 40 and isinstance(laatste["doel_plan"], (int, float)) and laatste["weekend_om"] == "12:35:00"
               and laatste["weekend_overdag"] in (True, False), "opslaan: getallen als getal, tijd als 12:35:00, schakelaar als ja/nee")
            ok("Opgeslagen" in page.locator("warmtepomp-paneel main").inner_text(), "melding: opgeslagen, integratie start opnieuw")

            print("Meldingen: naar wie (personen en Niet naar deze apparaten)")
            page.locator("warmtepomp-paneel .deel >> text=Meldingen: naar wie").click()
            page.wait_for_selector("warmtepomp-paneel select[data-naam=persoon_1]")
            ok(page.locator("warmtepomp-paneel select[data-naam=persoon_1]").input_value() == "person.robert", "persoon 1: Robert")
            tekst = page.locator("warmtepomp-paneel main").inner_text()
            ok("Niet naar deze apparaten" in tekst and "Pixel (Robert)" in tekst and "tablet muur" in tekst, "veld Niet naar deze apparaten met de apparaten")
            page.screenshot(path=str(AFDRUK / "naar_wie.png"))
            page.locator("warmtepomp-paneel .vink >> text=tablet muur").click()
            page.locator("warmtepomp-paneel button >> text=Opslaan").click()
            page.wait_for_selector("warmtepomp-paneel .goed")
            laatste = opgeslagen(page)
            ok(laatste["persoon_1"] == "person.robert" and laatste["niet_naar"] == ["mobile_app_tablet_muur"],
               "opslaan: persoon en de tablet bij Niet naar")

            print("Meldingen: welke (keuzelijst en vinkjes)")
            page.locator("warmtepomp-paneel .deel >> text=Meldingen: welke").click()
            page.wait_for_selector("warmtepomp-paneel .vinkjes")
            page.screenshot(path=str(AFDRUK / "meldingen.png"))
            aantal = page.locator("warmtepomp-paneel .vink input:checked").count()
            page.locator("warmtepomp-paneel .vink >> nth=0").click()
            page.locator("warmtepomp-paneel button >> text=Opslaan").click()
            page.wait_for_selector("warmtepomp-paneel .goed")
            laatste = opgeslagen(page)
            ok(isinstance(laatste["melding_soorten"], list) and len(laatste["melding_soorten"]) in (aantal - 1, aantal + 1),
               "soorten meldingen als lijst, één vinkje gewijzigd")

            print("Groep 5 (entiteiten kiezen)")
            page.locator("warmtepomp-paneel .deel >> text=Groep 5").click()
            page.wait_for_selector("warmtepomp-paneel select[data-naam=temp]")
            ok(page.locator("warmtepomp-paneel select[data-naam=temp]").input_value() == "sensor.klimaat_woonkamer_temperature",
               "huidige temperatuursensor gekozen")
            ok(page.locator("warmtepomp-paneel main h2").inner_text() == "Groep 5: Woonkamer", "titel met groep en kamer ingevuld")
            page.screenshot(path=str(AFDRUK / "groep5.png"))
            ok(page.locator("warmtepomp-paneel select[data-naam=schema]").input_value() == "schedule.warmtepomp_comfort", "schema gekozen")
            page.locator("warmtepomp-paneel .veld button >> text=Weekschema").click()
            ok(page.evaluate("window.__info") == "schedule.warmtepomp_comfort" and page.evaluate("window.__infoView") == "settings",
               "knop Weekschema naast het veld: opent het gekozen schema")
            page.locator("warmtepomp-paneel select[data-naam=schema]").select_option("")
            ok(page.locator("warmtepomp-paneel .veld button >> text=Weekschema").is_disabled(), "geen schema gekozen: knop uit")
            page.locator("warmtepomp-paneel button >> text=Annuleren").click()
            page.wait_for_selector("warmtepomp-paneel .deel")
            ok(any(a["method"] == "DELETE" for a in page.evaluate("window.__api")), "annuleren ruimt de flow op")

            print("Speakers (tijden en entiteiten)")
            page.locator("warmtepomp-paneel .deel >> text=Meldingen: speakers en stille uren").click()
            page.wait_for_selector("warmtepomp-paneel input[data-naam=stil_van]")
            page.screenshot(path=str(AFDRUK / "speakers.png"))
            page.locator("warmtepomp-paneel button >> text=Opslaan").click()
            page.wait_for_selector("warmtepomp-paneel .goed")
            laatste = opgeslagen(page)
            ok(laatste["stil_van"] == "22:00:00" and "speaker_1" in laatste, "speakers opslaan zonder wijziging")

            print("Overzicht terug")
            page.locator("warmtepomp-paneel nav button >> text=Overzicht").click()
            page.wait_for_selector("warmtepomp-paneel >> text=Standen")
            page.close()
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        page.goto(basis + "?gast=1")
        page.wait_for_function("window.__klaar === true")
        page.wait_for_selector("warmtepomp-paneel >> text=Standen")
        page.locator("warmtepomp-paneel nav button >> text=Instellingen").click()
        ok("Alleen een beheerder" in page.locator("warmtepomp-paneel main").inner_text(), "geen beheerder: wel overzicht, geen instellingen")
        page.close()
        browser.close()
    server.shutdown()
    ok(not fouten, f"geen fouten in de console ({fouten[:3]})")
    print(f"\n{TELLER[0]} controles. ALLES OK")


if __name__ == "__main__":
    main()
