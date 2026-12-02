# Overdracht

Stand van zaken, zodat een nieuwe chat of iemand anders verder kan zonder alles opnieuw uit te zoeken.

## Terugvalpunt

De branch **`stand-blueprints-c10`** is de stand van 1 december 2026, vóór de integratie. Op die branch wordt niets meer veranderd:

- Home Assistant werkt met blueprints, packages en helpers (zie `README.md`).
- De controller draait **C10**: regelen per kamer is ingebouwd, maar staat op **Woonkamer**. Er zijn nog geen stelmotoren.
- Werkt de integratie niet zoals gewenst, dan gaan we vanaf deze branch verder.

## De keten

Home Assistant → controller (ESP32, ESPHome, `controller/`, 192.168.1.192, CoE-node 32) → C.M.I. (192.168.1.153) → UVR610 (node 5).

- De UVR blijft altijd zelf veilig. Valt HA of de controller weg, dan regelt hij op de RAS in de woonkamer.
- De controller krijgt van HA: gewenste en gemeten woonkamertemperatuur, verwarmen toegestaan, koelvraag, vakantie, boiler laden, verdelergroepen en (vanaf C10) de kamers via de actie `esphome.warmtepomp_esp_kamers`.

## Werkafspraken

- Eerst een voorstel. Pas bouwen na "bouwen". Pull requests pas samenvoegen na "mergen".
- Nederlands, eenvoudige stap-voor-stap uitleg met tabellen.
- De thermostaat in de woonkamer pas aanpassen als dat gevraagd wordt.
- Controller-updates als complete bestanden (`warmtepomp-esp.yaml`, `warmtepomp.h`, `warmtepomp_web.h`) plus een zip als reserve.
- In de YAML blijven `manual_ip` 192.168.1.192 (gateway en dns 192.168.1.1) en het admin-geheim `warmtepomp_admin`.
- Geheimen staan alleen in `/config/esphome/secrets.yaml`: `wifi_ssid`, `wifi_password`, `fallback_password`, `warmtepomp_api_key`, `ota_password`, `web_password`, `warmtepomp_admin`. Nooit de waarden in bestanden of documenten.

## Controller C10 in het kort

- Actie `kamers`: lijsten van zes waarden (groep 1 t/m 6) met `temp`, `vocht`, `doel`, `stand` (0 geen regeling, 1 regelen, 2 uit), `bodem`, `vocht_max` en `naam`. Onbekend: temperatuur −100, vocht −1, doel, bodem en vochtgrens 0.
- Website, Geavanceerd, Regeling per kamer: Woonkamer (standaard) of Per kamer, marges 0,2 K, maximaal 3 starts per uur, gegevens te oud na 15 min, vocht te hoog na 30 min.
- Zonder stelmotoren laat Per kamer alleen zien wat elke klep zou doen. De UVR krijgt de kamer met de grootste vraag pas als er stelmotoren zijn.
- Terugval naar de woonkamer als HA weg is of de kamergegevens te oud zijn.
- Meldingen 16 Kamersensor weg, 17 Luchtvochtigheid te hoog, 18 Klep reageert niet.
- Sensor `Kamerregeling` in HA: Woonkamer, Per kamer (alleen tonen), Per kamer met de kamer die de UVR volgt, of Per kamer gekozen maar terugval.

## Groepen op de verdeler

| Groep | Kamer |
| --- | --- |
| 1 | Badkamer |
| 2 | Slaapkamer |
| 3 | Hobbykamer |
| 4 | Kinderkamer (Flinn) |
| 5 | Woonkamer |
| 6 | Keuken (deelt de sensor van de woonkamer) |

## Integratie: plan

Eén integratie in deze repository (via HACS), die de blueprints, packages en helpers stap voor stap vervangt. De controller blijft via ESPHome Builder.

| Fase | Inhoud |
| --- | --- |
| I1 | Kamers: wizard, thermostaat per kamer, weekschema per kamer, toeslag, bodem en vochtgrens, gegevens naar de controller, dashboardbestand. Vervangt nog niets. |
| I2 | Woonkamer en thermostaat (vervangt de blueprints woonkamer en thermostaat) |
| I3 | Boiler, energie en meldingen (vervangt de overige blueprints); daarna de oude automatiseringen weg |

Per onderdeel een stand Uit, Meekijken of Regelen. Oude automatiseringen kun je uitzetten (niet verwijderen) om terug te kunnen.

Gemaakte keuzes (interview 1 december 2026):

- Elke kamer stuurt zijn eigen klep, ook woonkamer en keuken. Open/dicht met hysterese, minimale tijd per stand 30 min (instelbaar op de controller).
- Sensor weg: klep open en melding. Geen noodstand: HA weg is alles open.
- De UVR krijgt de kamer met de grootste vraag. Buffer: telkens de koudste groep. Te veel starts: een groep extra open.
- Eigen weekschema per kamer (schema-helper; dezelfde helper voor meer kamers mag). Vakantie: één knop voor het hele huis (de schakelaar Vakantie van de controller). Toeslag bij aanwezigheid per kamer.
- Bodemtemperatuur en vochtgrens per kamer. Een kamer mag Uit (klep dicht, bodem en vocht bewaakt).
- Meldingen (instelbaar): vocht te hoog, sensor weg of batterij leeg, klep reageert niet. Kamer te koud bestaat, standaard uit.
- Dashboard: automatisch bijgehouden bestand plus YAML. Koelen per kamer voorbereid.
- Zigbee via Zigbee2MQTT. Stelmotoren nog niet gekocht, voorkeur NO.

## Testen

- Controller: zie `controller/README.md`.
- Integratie: `python3 tests_integratie/test_integratie.py` (zie `tests_integratie/README.md`).

## Integratie I1 (gebouwd 1 december 2026)

- `custom_components/warmtepomp/`: wizard (controller, groep 1 t/m 6, aanwezigheid, stand), per kamer `climate.warmtepomp_<kamer>`, `sensor.warmtepomp_<kamer>_doel_nu` en `_dauwpunt`, en `select.warmtepomp_kamers_stand`.
- Stuurt elke minuut (en 3 seconden na een wijziging) `esphome.warmtepomp_esp_kamers`, behalve als de stand Uit is.
- Reparaties: controller niet gevonden, Regelen terwijl de controller op Woonkamer staat, Meekijken of Uit terwijl de controller op Per kamer staat.
- Dashboard: de integratie schrijft `/config/warmtepomp_kamers.yaml`; een YAML-dashboard in `configuration.yaml` wijst ernaar (zie `dashboard/Kamers.md`).
- Sinds HA 2026.11 is HACS ingebouwd als Marketplace (Add from link). Zonder releases installeert de Marketplace de nieuwste commit van `main`.
- 0.1.1 (2 december 2026): verwijzingen naar andere entiteiten worden bewaard als vast nummer uit het entiteitenregister (UUID), want HA 2026 zet ruimte en apparaat in de entity-ID. Migratie van 0.1.0 in `async_migrate_entry` (MINOR_VERSION 2). Na hernoemen volgt de regeling de nieuwe ID en wordt het dashboardbestand opnieuw geschreven.
- 0.2.0 (I2, 2 december 2026): woonkamer naar de UVR (`woonkamer.py`). Stand Woonkamer (Uit, Meekijken, Regelen). Bij Regelen: gemeten (bij verandering en elke 5 min), gewenst (15 tot 25, alleen bij verandering), verwarmen toegestaan, koelvraag. De thermostaat van de woonkamergroep (standaard 5) heeft Auto, Heat, Cool, Off en de voorinstelling Vakantie. Getallen Comfort, Laag, Toeslag per kamer en Vakantietemperatuur, bewaard in de opties zonder herladen. Reparaties: oude automatisering nog aan (via `blueprint_in_automation`), niemand stuurt de woonkamer, controller onvolledig. Migratie naar MINOR_VERSION 3 zoekt de controller-entiteiten erbij en zet Woonkamer op Meekijken.
- 0.2.1 (2 december 2026): voorinstelling Vakantie (geen, vakantie) op elke thermostaat, voor het hele huis via de schakelaar Vakantie van de controller. Een stand kiezen op vakantie zet vakantie uit. Melding bij aan en uit (persistent_notification, en optioneel notify.<K_MELDING>). Logo in `custom_components/warmtepomp/brand/` (icon.png 256, icon@2x.png 512; HA 2026.11 serveert brand-afbeeldingen van eigen integraties), bron in `docs/logo/warmtepomp-logo.svg`.
- HA 2026.11: climate gebruikt `native_current_temperature`, `native_target_temperature` en `native_temperature_unit`; validatie loopt via Probatio (`import voluptuous` blijft werken).
