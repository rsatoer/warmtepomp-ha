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
- Bij elke vraag om iets te controleren: zeggen in welk systeem (Home Assistant, de controllerwebsite of de C.M.I.) en het precieze pad daar.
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
| 4 | Kinderkamer |
| 5 | Woonkamer |
| 6 | Keuken (deelt de sensor van de woonkamer) |

## Integratie: plan

Eén integratie in deze repository (via HACS), die de blueprints, packages en helpers stap voor stap vervangt. De controller blijft via ESPHome Builder.

| Fase | Inhoud |
| --- | --- |
| I1 | Kamers: wizard, thermostaat per kamer, weekschema per kamer, toeslag, bodem en vochtgrens, gegevens naar de controller, dashboardbestand. Vervangt nog niets. |
| I2 | Woonkamer en thermostaat (vervangt de blueprints woonkamer en thermostaat) |
| I3a | Meldingen (vervangt de blueprint meldingen en het script melding versturen) |
| C11 | Controller: boiler als buffer (stopregel bij afname van het net, gemeten vermogen). Gebouwd 4 december 2026 |
| I3b | Boiler en energiecontract (vervangt de blueprint boiler en de packages energiecontract en boiler); daarna de oude automatiseringen weg |
| C12 / I3c | Controller: laadvermogen over de hele lading. Integratie 0.4.1: nachtvenster per graad tot 48 °C, bewaking, weekend 12:20. Gebouwd 13 december 2026 |
| P1 | Eigen pagina **Warmtepomp** in de zijbalk (via de integratie, `panel_custom`): overzicht en alle instellingen op één plek, in de stijl van de controllerwebsite. Gebouwd 14 december 2026 (0.5.0) |
| 0.6.0 | Meldingen naar personen, wie regelt, verbeteringen pagina, README voor anderen. Gebouwd 14 december 2026 |
| I4 | Koelen met het dauwpunt van alle kamers (HA neemt het over; zonder HA koelt de UVR zoals de installateur het maakte, functie 32 in het voorjaar herschrijven). Nog niet bouwen |

Per onderdeel een stand Uit, Meekijken of Regelen. De oude automatiseringen zijn bij Robert verwijderd (december 2026); de blueprints en packages staan in de README onder *Verouderd*.

Gemaakte keuzes (interview 1 december 2026):

- Elke kamer stuurt zijn eigen klep, ook woonkamer en keuken. Open/dicht met hysterese, minimale tijd per stand 30 min (instelbaar op de controller).
- Sensor weg: klep open en melding. Geen noodstand: HA weg is alles open.
- De UVR krijgt de kamer met de grootste vraag. Buffer: telkens de koudste groep. Te veel starts: een groep extra open.
- Eigen weekschema per kamer (schema-helper; dezelfde helper voor meer kamers mag). Vakantie: één knop voor het hele huis (de schakelaar Vakantie van de controller). Toeslag bij aanwezigheid per kamer.
- Bodemtemperatuur en vochtgrens per kamer. Een kamer mag Uit (klep dicht, bodem en vocht bewaakt).
- Meldingen (instelbaar): vocht te hoog, sensor weg of batterij leeg, klep reageert niet. Kamer te koud bestaat, standaard uit.
- Dashboard: automatisch bijgehouden bestand plus YAML. Koelen per kamer voorbereid.
- Zigbee via Zigbee2MQTT. Stelmotoren nog niet gekocht, voorkeur NO.

Gemaakte keuzes I3 (interview 3 december 2026):

- Meldingen (I3a): controller, kamers en boilerplan, elke soort aan of uit te zetten in de integratie. Speakers: woonkamer, slaapkamer en hobbykamer (nooit die in de kinderkamer), stille uren 22:00 tot 07:30. Een speaker spreekt pas bij beweging in zijn kamer (zonder eigen sensor: beweging ergens in huis), ook 's avonds als er iemand thuis is maar nog niets getript is. Opgelost of bevestigd voordat iemand er is: niets zeggen.
- Overstap per onderdeel met de standen Uit, Meekijken en Regelen, ook voor Meldingen en Boiler.
- Energiecontract (Vast, Variabel, Dynamisch, dag/nacht, begin daltarief, Nord Pool) in de integratie; het package `energiecontract.yaml` kan daarna weg.
- Boiler (I3b): dezelfde regels als de blueprint (avondplan, ochtendplan, Forecast.Solar, Nord Pool, weekend overdag), plus:
  - Laadduur leren uit de laatste **7** laadbeurten (een week), de middelste waarde; tot die er zijn 70 min.
  - Controle achteraf als melding én leerpunt: de melding zegt wat hij nu doet en wat hij leert (bijvoorbeeld de drempel "genoeg zon" een stap hoger, maximaal +50 %, terug na een week zonder misser). Missers 30 dagen bijhouden; 3 keer dezelfde in 7 dagen geeft een melding "dit wordt een patroon". Knop om de leerpunten te wissen.
  - Geen instelling Salderen: de planning blijft zoals nu. In plaats daarvan **boiler als buffer**: zonneladen op de P1-meter (de controller doet dat al: start bij 2,5 kW teruglevering na 10 min, boiler onder 48 °C) stopt voortaan als er 5 min meer dan 0,5 kW van het net komt, pas na minstens 20 min draaien (compressor); daarna weer laden bij genoeg zon tot vol. Het vermogen van de warmtepomp wordt gemeten met de P1-meter (nu vast 3,5 kW). Dat moet in de controller (C11), zodat het ook zonder HA werkt. Verwachting: ongeveer 1,5 kWh stroom per dag buffer.
  - In de winter komt er weinig zon: de verwachting van Forecast.Solar beslist, geen vaste maandregel.
  - Negatieve prijs (alleen Dynamisch): extra laden.
  - Wat is het goedkoopst: zon met een beetje bijhalen, 's nachts, of een negatieve of heel lage prijs. De integratie rekent het elke dag uit (prijzen en zonverwachting) en zet `zon_start_kw` op de controller hoger of lager. Vuistregel: zon wint als het deel eigen zon groter is dan (dagprijs − nachtprijs) / (dagprijs − terugleverwaarde).
  - Opties, standaard uit: boilerkaart op het dashboard, laadlogboek (laatste 20), opruimhulp (Reparaties: wat aan oude automatiseringen, helpers en packages weg kan).
  - Melding boilerplan elke dag, standaard aan (handig in het begin, later uit te zetten).
- Panelen terugregelen (SMA beperken als de boiler vol is): later, niet in I3.
- Gekozen 4 december 2026: geen app (add-on), de integratie blijft. Wel later een eigen pagina in de zijbalk (P1), na I3b, zodat de instellingen dan vaststaan.

## Testen

- Controller: zie `controller/README.md`.
- Integratie: `python3 tests_integratie/test_integratie.py` (zie `tests_integratie/README.md`).
- Pagina in de zijbalk: `python3 tests_paneel/test_paneel.py` (Playwright met Chromium; draait eerst de integratietest voor de echte formulieren).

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
- 0.3.0 (I3a, 4 december 2026): meldingen (`meldingen.py`). Volgt de tekstsensor Melding van de controller zoals de oude blueprint (zelfde teksten en advies, notification_id `warmtepomp_melding`, tag `warmtepomp`), plus controller offline via Melding actief. Kamermeldingen per klimaatsensor (woonkamer en keuken samen): sensor weg na 15 min, batterij (zelfde apparaat, of naam met `_battery`) onder de grens en weer goed 10 % hoger, vocht een half uur boven de grens en weer goed 5 % eronder, te koud 3 uur 1,5 graad onder het doel (standaard uit). Kamerteksten van de controller (Kamersensor weg, Luchtvochtigheid te hoog) worden niet dubbel gemeld; Klep reageert niet wel. Speakers: tts.speak per speaker zodra zijn bewegingssensor aan staat (zonder sensor: een bewegingssensor ergens in huis; zonder sensoren: iemand thuis), niet in de stille uren of tijdens een onderhoudsklus; de wachtrij staat in `.storage/warmtepomp.meldingen` en overleeft een herstart. Stand Meldingen: bij Meekijken gaat alleen wat van de controller komt niet de deur uit. Knoppen Meldingen: test en Meldingen: bevestigen (drukt ook Melding bevestigen van de controller). Reparaties: oude meldingen-automatisering aan, niemand verstuurt, telefoon niet gevonden. Wizard: stappen Meldingen en Speakers en stille uren (de telefoon verhuist van Aanwezigheid naar Meldingen). Migratie naar MINOR_VERSION 4 zoekt de controller-entiteiten en zet Meldingen op Meekijken. Zie `dashboard/Meldingen.md`.
- 0.3.1 (4 december 2026): Configureren in duidelijke delen: *Meldingen: welke* (soorten, batterijgrens, offline na; met een uitleg-tabel dat een melding altijd naar Home Assistant gaat en telefoon en speakers erbij komen), *Meldingen: telefoon* (telefoon 1 = `melding`, optioneel telefoon 2 = `melding_2`, elk met een eigen lijst `melding_soorten_1` / `melding_soorten_2`; ontbreekt de lijst, dan alles) en *Meldingen: speakers en stille uren*. De vier controller-entiteiten voor meldingen staan nu bij Controller. In de telefoonlijst alleen `mobile_app_...` (persistent_notification stond er eerst in en werd per ongeluk gekozen). Reparatie per telefoon. Geen migratie nodig (MINOR_VERSION blijft 4).

## Controller C11 (gebouwd 4 december 2026)

- Boiler als buffer (instelling `buffer`, standaard aan, website Basis > Boiler laden). Het **overschot** is de teruglevering plus het laadvermogen: de zonnestroom die er voor de boiler is. Starten blijft bij `zon_start_kw` (2,5 kW); het verschil met het laadvermogen komt van het net, en dat mag (keuze Robert: na salderen goedkoper dan 's nachts laden). Zakt het overschot `buffer_stop_min` (5) minuten onder `zon_start_kw` min `buffer_stop_kw` (marge 0,5, dus 2,0 kW), dan stopt hij, maar pas na `buffer_min_loop` (20) minuten laden. Daarna laadt hij door tot vol als er weer 10 minuten genoeg zon is. Buffer uit: zoals C10 (stop als het overschot 5 min onder `zon_stop_kw` zakt).
- Laadvermogen: de controller meet het zelf met de P1-meter (P1 vlak voor het laden en na 5 minuten laden; tussen 1 en 6 kW; gemiddeld met 30 % nieuw). Begint na een herstart weer op 3,5 kW. Sensor *Laadvermogen boiler (gemeten)*; in de status als `boil.lw`.
- Test: `tests/test_c11.cpp`.
- 0.4.0 (I3b, 7 december 2026): boiler en energiecontract (`boiler.py`). Home Assistant adviseert, de controller laadt (keuze Robert). Avondplan een kwartier voor *Avondcheck om* van de controller (venster: nacht zoeken vanaf, of het daltarief; Dynamisch: goedkoopste Nord Pool-blok; grens 45 of 40 bij genoeg zon morgen; negatief: 50). Melding boilerplan 5 min na de avondcheck. Om 06:00 grens 45 en de startgrens van het zonneladen uit de prijzen (`startgrens_kw`: deel = (dag − nacht) / (dag − terug), 0,2 tot 1, maal het gemeten laadvermogen; prijzen leeg = niet aanpassen). Overdag niets forceren, ook niet in het weekend: de controller laadt op zon en breekt af en wacht als de zon een tijd tegenvalt (keuze Robert; de UVR is daarop ingericht). Weekend overdag betekent alleen: 's nachts de wachtgrens als morgen weekend is. Alleen bij een negatieve prijs overdag (Dynamisch) de knop één keer laden. De startgrens uit de prijzen nooit onder `min_startgrens` (1,5 kW). Leren: laadduur (mediaan van 7), zon viel tegen (+10 % op genoeg zon vanaf, max +50 %, na 7 dagen terug), niet geladen, niet warm genoeg, plan niet aangenomen (na 10 s nog een poging), patroon bij 3 in 7 dagen. Controles alleen bij Regelen en alleen voor plannen die echt op de controller staan. Nieuwe soorten meldingen *boiler* en *boilerplan*. Wizard: Energiecontract, Boiler: plan, Boiler: controller; stand Boiler. Migratie naar MINOR_VERSION 5 (Meekijken, boilerplan voor telefoon 1). Opties boilerkaart, laadlogboek, opruimhulp (Reparaties *opruimen*). Zie `dashboard/Boiler.md`.

## Controller C12 en integratie 0.4.1 / I3c (gebouwd 13 december 2026)

Aanleiding: de data van 6 tot 13 december. Het gemeten laadvermogen zakte van 3,1 naar 2,4 kW, omdat de compressor tijdens het laden oploopt (ongeveer 2,0 kW aan het begin, 2,5 kW na 5 minuten, 3,5 kW aan het eind; gemiddeld 2,6 tot 3,0 kW volgens de energiemeter). De laadduur hangt af van hoe koud de boiler is: ongeveer 29 minuten plus 3,1 minuut per graad (klopt voor de vier ladingen van 6, 7, 9 en 12 december). En de weekendoptie van 0.4.0 wachtte wel op het weekend, maar laadde overdag nooit (fout van Claude): zaterdag 12 december was de boiler om 12:00 34 °C bij 2,4 kWh zon; de oude automatisering laadde om 12:20.

- C12 (`warmtepomp.h`): laadvermogen = gemiddelde van de P1-meter vanaf minuut 5 tot het eind van de lading, min het gemiddelde over 2 minuten voor de start; 30 % nieuw, tussen 1 en 6 kW. Niet gemeten bij een lading korter dan 15 minuten, als de compressor in de 2 minuten ervoor draaide (verwarmen), of als de controller het zonneladen stopte (dan veranderde de zon onderweg). Bewaard in de voorkeuren (`WPL1`), dus niet meer terug naar 3,5 kW na een herstart. Logregel *Laadvermogen gemeten over N min*. Test: `tests/test_c12.cpp`; `test_c11.cpp` aangepast (meet niet meer na 5 minuten).
- I3c (`boiler.py`, 0.4.1):
  - Laadduur = 29 + minuten per graad × (doel − (S6 − 2)), tussen 30 en 240 minuten; S6 onbekend: 70. Doel = *Nachtvenster plannen tot* (`doel_plan`, 48 °C; keuze Robert: het hoeft niet elke keer 52 te worden). Minuten per graad: mediaan van de laatste 7 laadbeurten met minstens 5 graden erbij ((minuten − 29) / graden, tussen 1 en 8); minder dan 3: 3,1.
  - Bewaking: de laatste 2 nachtladingen (start buiten *Overdag*) allebei onder doel − 2 °C: melding en leerpunt *te_kort* en de volgende plant hij tot 52 °C. Vervangt de oude controle *niet warm genoeg* (3 °C onder de grens, ook overdag).
  - Negatieve prijs (Dynamisch): venster tot 52 °C.
  - Weekend (keuze Robert: A, zoals de oude automatisering): met *In het weekend overdag laden* aan, op zaterdag en zondag om *Weekend: één keer laden om* (`weekend_om`, 12:20) bij Regelen de knop *Boiler één keer laden* als S6 onder de normale grens is en hij niet laadt. Meekijken: alleen in het attribuut *weekend*. De controle *zon viel tegen* telt alleen als hij op de zon wachtte (`wacht_zon`), niet op het weekend.
  - Geen migratie nodig (nieuwe instellingen hebben een standaard).
  - Tests: 497 controles.
- Advies UVR (geen bouwwerk): C8u laten staan. De compressor draait nu precies 10 minuten: de minimale looptijd van 15 minuten telt vanaf de warmtevraag, en de vrijgave (A3) komt pas na de timer *Vertragingstijd 2* (4 min) en de vertraging op A3 (1 min). Langer laten draaien levert weinig op: S4 haalt dan T.opw.MAX (43 °C). Meer doorstroming geeft geen rustigere runs (keuze Robert: niet doen). Robert zet Niveau van Cv-groep Woonkamer op +1 K (claudeC8v), zodat de thermostaat klopt met de echte temperatuur.

## Integratie 0.5.0 / P1: pagina in de zijbalk (gebouwd 14 december 2026)

- Gevraagd door Robert ("bouw p1 maar"), na het voorstel van 4 december: geen app, wel een eigen pagina in de zijbalk met overzicht en alle instellingen, in de stijl van de controllerwebsite.
- `paneel.py`: één keer per keer dat HA draait de map `paneel/` op `/warmtepomp_paneel/` (met het lettertype WP Kop van de controllerwebsite) en het websocket-commando `warmtepomp/overzicht`; de pagina zelf via `panel_custom` (titel Warmtepomp, `mdi:heat-pump`, voor iedereen, geen iframe). Herladen laat de pagina staan; verwijderen van de integratie haalt hem weg. Lukt de pagina niet, dan logt hij dat en werkt de rest door.
- `paneel/warmtepomp-paneel.js`: web component met shadow DOM, zonder bouwstap. Overzicht uit `hass.states` (hooguit één keer per seconde opnieuw getekend, alleen als er iets veranderde). Instellingen via de REST-API van de opties-flow, dus dezelfde stappen en controles als Configureren; eigen weergave van de selectors (getal, schakelaar, tijd, keuze, meerdere keuzes, entiteit met zoeken, meerdere entiteiten, tekst). Alleen beheerders.
- Keuzes (Claude, 14 december): de pagina is voor iedereen zichtbaar, wijzigen alleen voor beheerders (zoals Configureren); Boiler één keer laden met twee keer tikken; kamers en thermostaat openen het gewone venster van HA.
- Manifest: `dependencies` frontend, http, panel_custom, websocket_api.
- Tests: integratie 514 controles (pagina, overzicht, herladen, verwijderen); browser 52 controles (`tests_paneel/`).

## Integratie 0.6.0 (gebouwd 14 december 2026)

Gevraagd door Robert na het gebruik van de pagina ("ok. bouwen?"), punten 1 tot en met 8 van de lijst; koelen (I4) is een aparte stap.

- **Meldingen naar personen** (`meldingen.py`, `config_flow.py`): *Meldingen: naar wie* met `persoon_1` en `persoon_2` (person-entiteiten, bewaard als UUID) en `niet_naar` (lijst van notify-diensten). De apparaten van een persoon: `device_trackers` van de persoon, in het entiteitenregister platform `mobile_app`, de config entry daarvan, `data["device_name"]`, dus `notify.mobile_app_<slug>`. Een nieuwe telefoon met de app gaat dus vanzelf mee. In de keuzelijst *Niet naar deze apparaten* staat de naam van het apparaat met de persoon. Een oude telefoon zonder persoon blijft werken (`melding`, `melding_2`). Reparaties `meldingen_persoon_geen_app` en `meldingen_persoon_2_geen_app`. Migratie naar MINOR_VERSION 6: een telefoon die bij een persoon hoort, wordt die persoon.
- **Wie regelt** (`kamers.py`, `boiler.py`, `sensor.py`): enum-sensoren *Woonkamer: wie regelt* (`home_assistant`, `warmtepomp`) en *Boiler: wie regelt* (`home_assistant`, `controller`, `warmtepomp`), met het attribuut *uitleg*. Woonkamer: Regelen met de woonkamergroep en de controller-entiteiten bereikbaar = Home Assistant, anders de warmtepomp (RAS). Boiler: controller weg of *Boiler regelen door ESP* uit = de warmtepomp (tijdprogramma); niet op Regelen of iets ontbreekt = de controller; anders Home Assistant. De reparaties *woonkamer_niemand* en *boiler_niemand* gebruiken dezelfde tekst; geen staat meer voor de oude automatisering.
- **Pagina**: *Regelt op* (woning, of kamer met de grootste vraag) in plaats van de ruwe tekst Regeling; lampjes groen = werkt, oranje = terugval, rood = weg (geen grijs meer bij iets dat werkt); per stand één zin wat er nu gebeurt; knop **Weekschema** bij de woonkamer en naast het veld Weekschema (opent `hass-more-info` met `view: "settings"`, de editor van de schedule-helper); het blok Meldingen (laatste, Testmelding, Bevestigen) staat bij Instellingen boven de tegels van Meldingen; wie regelt in de blokken Woonkamer en Boiler. Het overzicht geeft per kamer ook `schema`.
- **GitHub**: README voor anderen (Engelse samenvatting, tekening `docs/architectuur.svg`, schermafdrukken met nepgegevens in `docs/afbeeldingen/`, CoE-tabel), `docs/UVR-en-CMI.md`, MIT-licentie, namen van gezinsleden algemeen gemaakt (in oude commits staan ze nog). De beschrijving van de repository kan Claude niet zetten (geen schrijfrecht op de instellingen via de proxy): Robert doet dat zelf.
- Nog niet algemeen: `controller/web/analyse_kern.js` gebruikt de sensornaam van de kinderkamer om de HA-export te herkennen. Dat verandert pas bij een volgende controllerbouw (de website zit in `warmtepomp_web.h`).
- Tests: integratie 534 controles, browser 86 controles.
