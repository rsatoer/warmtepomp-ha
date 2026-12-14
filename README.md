<p align="center"><img src="docs/logo/warmtepomp-logo.svg" width="96" alt=""></p>

# Warmtepomp voor Home Assistant

> **In English.** A Home Assistant integration plus an ESP32 controller (ESPHome) for a heat pump that is run by a Technische Alternative **UVR610** with a **C.M.I.** Home Assistant decides what should happen (a thermostat and week schedule per room, a boiler plan from energy prices and the solar forecast, notifications to people and speakers). The controller translates this to CAN over Ethernet. The UVR stays in charge of safety and falls back to its own program whenever Home Assistant or the controller disappears. The documentation is in Dutch.

Een Home Assistant-integratie en een controller (ESP32 met ESPHome) voor een warmtepomp die geregeld wordt door een **UVR610** met een **C.M.I.** van Technische Alternative.

![De keten: Home Assistant, controller, C.M.I. en UVR610](docs/architectuur.svg)

**Home Assistant beslist, de controller vertaalt, de UVR blijft de baas.** Valt Home Assistant of de controller weg, dan regelt de UVR weer zoals de installateur het maakte: op de ruimtevoeler (RAS) en met het tijdprogramma van de boiler.

## Wat het doet

| Onderdeel | Wat |
| --- | --- |
| **Kamers** | Een thermostaat per kamer, met weekschema, toeslag als er iemand thuis is, bodemtemperatuur, vochtgrens en vakantie. Met stelmotoren op de verdeler regelt elke kamer zijn eigen klep. |
| **Woonkamer** | De gewenste en gemeten temperatuur naar de UVR. De thermostaat van de woonkamer is de huisthermostaat. |
| **Boiler** | Elke avond een plan: het goedkoopste nachtvenster, wachten op de zon, de laadduur geleerd uit eerdere ladingen. De controller laadt op zon met de P1-meter. |
| **Meldingen** | Storingen met advies, sensor weg, batterij bijna leeg, vocht te hoog, vakantie. Naar **personen** (al hun telefoons met de app) en naar speakers die pas spreken als er iemand is. |
| **Pagina** | Een eigen pagina **Warmtepomp** in de zijbalk: overzicht, standen, wie er regelt, en alle instellingen op één plek. |
| **Controller** | Eigen website, bewaking van doorstroming en storingen, begeleide onderhoudsklussen, logboek, analyse van de C.M.I.-logs. |

Elk onderdeel heeft een **stand**: **Uit**, **Meekijken** (alleen laten zien wat hij zou doen) of **Regelen**. Zo kun je rustig kijken voordat Home Assistant het overneemt.

## Schermen

<p>
<img src="docs/afbeeldingen/paneel-overzicht.png" width="640" alt="De pagina Warmtepomp: overzicht">
<img src="docs/afbeeldingen/paneel-telefoon.png" width="150" alt="Dezelfde pagina op een telefoon">
</p>

*Schermafdrukken met nepgegevens uit de browsertest.* Meer: [instellingen](docs/afbeeldingen/paneel-instellingen.png), [meldingen naar wie](docs/afbeeldingen/paneel-naar-wie.png).

## Wat je nodig hebt

| Wat | Opmerking |
| --- | --- |
| UVR610 met C.M.I. | Met CoE. Het UVR-programma moet de CAN-ingangen van de controller gebruiken, zie [De C.M.I. en de UVR610 instellen](docs/UVR-en-CMI.md). |
| ESP32 | De controller, geïnstalleerd met ESPHome. Zie [controller/README.md](controller/README.md). |
| Home Assistant | 2026.11 of nieuwer. |
| Per kamer een temperatuur- en vochtsensor | Bijvoorbeeld Zigbee. Mag ook alleen in de woonkamer. |
| Optioneel | P1-meter (HomeWizard) voor laden op zon, Forecast.Solar, Nord Pool (dynamisch contract), de Home Assistant-app, speakers met tekst-naar-spraak, zes stelmotoren op de verdeler. |

## Installeren

| Stap | Wat | Uitleg |
| --- | --- | --- |
| 1 | De controller installeren met ESPHome | [controller/README.md](controller/README.md) |
| 2 | De C.M.I. en het UVR-programma instellen | [docs/UVR-en-CMI.md](docs/UVR-en-CMI.md) |
| 3 | De integratie installeren: **Instellingen > Marketplace > Add from link**, `rsatoer/warmtepomp-ha`, en herstarten. Zonder de Marketplace: zet `custom_components/warmtepomp` in `/config/custom_components/` | [dashboard/Kamers.md](dashboard/Kamers.md) |
| 4 | **Instellingen > Apparaten en diensten > Integratie toevoegen > Warmtepomp**. De wizard vindt de controller zelf. | [dashboard/Kamers.md](dashboard/Kamers.md) |
| 5 | Op de pagina **Warmtepomp** in de zijbalk: kijk een paar dagen mee, en zet daarna elk onderdeel op **Regelen** | [dashboard/Paneel.md](dashboard/Paneel.md) |

## CoE-kanalen in het kort

| Richting | Digitaal | Analoog |
| --- | --- | --- |
| Controller (knoop 32) naar de UVR | 1 HA verbonden, 2 verwarmen toegestaan, 3 boiler laden nu, 4 controller regelt boiler, 5 koelvraag, 7 eenmalig laden, 8 tot en met 10 klussen (compressor, bronpomp, cv-pomp uit) | 1 gewenste ruimtetemperatuur, 2 laagste aanvoer bij koelen, 5 gemeten ruimtetemperatuur |
| C.M.I. naar de controller | 1 tot en met 9 storingen, 10 tot en met 15 uitgangen A1 tot en met A6 | 1 tot en met 6 voelers S1 tot en met S6, 7 stand van de RAS, 8 boiler laadt tot, 9 gewenste kamer, 10 gewenste aanvoer, 11 gemeten kamer |

Alle CAN-ingangen in de UVR: timeout 10 minuten, bij timeout uit. De volledige tabellen staan in [docs/UVR-en-CMI.md](docs/UVR-en-CMI.md).

## Documentatie

| Bestand | Over |
| --- | --- |
| [docs/UVR-en-CMI.md](docs/UVR-en-CMI.md) | De C.M.I. en de UVR610 instellen |
| [dashboard/Kamers.md](dashboard/Kamers.md) | Installeren, de wizard, kamers en vakantie |
| [dashboard/Woonkamer.md](dashboard/Woonkamer.md) | De woonkamer naar de UVR |
| [dashboard/Meldingen.md](dashboard/Meldingen.md) | Meldingen, personen en speakers |
| [dashboard/Boiler.md](dashboard/Boiler.md) | Boilerplan, energiecontract en leren |
| [dashboard/Paneel.md](dashboard/Paneel.md) | De pagina in de zijbalk |
| [controller/README.md](controller/README.md) | De controller installeren, bouwen en testen |

## Versies

| Versie | Inhoud |
| --- | --- |
| 0.1 | Kamers: thermostaat per kamer met weekschema, toeslag en vakantie; de kamers naar de controller |
| 0.2 | Woonkamer naar de UVR; vakantie op elke thermostaat |
| 0.3 | Meldingen: controller, kamers en vakantie; speakers pas bij beweging; twee ontvangers met elk een eigen keuze |
| 0.4 | Boiler en energiecontract: plan op tarieven en zon, leren; 0.4.1: nachtvenster per graad, bewaking, weekend |
| 0.5 | Eigen pagina **Warmtepomp** in de zijbalk |
| 0.6 | Meldingen naar personen (met *Niet naar deze apparaten*); sensoren *Woonkamer: wie regelt* en *Boiler: wie regelt*; pagina: *Regelt op*, groene lampjes, één zin per stand, knoppen naar het weekschema, laatste melding bij Instellingen |

## Mappen

| Map | Wat |
| --- | --- |
| `custom_components/warmtepomp/` | De integratie |
| `controller/` | De controller: ESPHome-bestanden, website, tests, handboek |
| `docs/` | Tekening, schermafdrukken, de instellingen van de C.M.I. en de UVR |
| `dashboard/` | Uitleg per onderdeel |
| `tests_integratie/` | Test van de integratie met een nagemaakte Home Assistant |
| `tests_paneel/` | Browsertest van de pagina in de zijbalk |
| `OVERDRACHT.md` | Stand van zaken en werkafspraken |

## Verouderd: blueprints en packages

Vóór de integratie liep alles met blueprints, packages en helpers. Die staan nog in `blueprints/`, `packages/` en een paar bestanden in `dashboard/` (`Boiler_blueprint.md`, `H3-helpers.md`, `H5-helpers.md`, `Thermostaat.md`, `warmtepomp_dashboard.yaml`, `warmtepomp_tabblad.yaml`). **Je hebt ze niet nodig**: de integratie doet het allemaal. Gebruik je ze nog, verwijder dan de automatiseringen zodra het onderdeel in de integratie op Regelen staat; Reparaties zegt welke nog aan staan. De stand van vóór de integratie staat in de branch `stand-blueprints-c10`.

## Licentie

MIT, zie [LICENSE](LICENSE). Gebruik op eigen risico: verkeerde instellingen in de UVR kunnen je warmtepomp laten stoppen of slecht laten werken.
