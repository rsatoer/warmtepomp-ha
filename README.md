# Warmtepomp en Home Assistant

Blueprints voor de warmtepomp (Technische Alternative UVR610 met C.M.I., aangestuurd via een controller: een ESP32 met CoE).
Je kiest alles grafisch in Home Assistant: telefoon, speakers en sensoren.

## Integratie Warmtepomp

Eén integratie die stap voor stap de blueprints, packages en helpers vervangt.

| Fase | Versie | Inhoud | Uitleg |
| --- | --- | --- | --- |
| I1 | 0.1 | Kamers: thermostaat per kamer met weekschema, toeslag en vakantie; de kamers naar de controller | `dashboard/Kamers.md` |
| I2 | 0.2 | Woonkamer naar de UVR; vervangt de blueprints woonkamer en thermostaat (na overstappen). 0.2.1: vakantie op elke thermostaat met melding, eigen logo | `dashboard/Woonkamer.md` |
| I3a | 0.3 | Meldingen: controller, kamers (sensor weg, batterij, vocht) en vakantie; speakers pas bij beweging; vervangt de blueprint meldingen en het script (na overstappen). 0.3.1: twee telefoons met elk een eigen keuze, Configureren in aparte delen | `dashboard/Meldingen.md` |
| I3b | 0.4 | Boiler en energiecontract: Home Assistant adviseert (tarieven, zonverwachting, leren), de controller laadt; samen met C11 (boiler als buffer). 0.4.1 (I3c): nachtvenster tot ongeveer 48 °C met geleerde minuten per graad, bewaking (twee keer te kort: de volgende tot 52 °C), in het weekend om 12:20 één keer laden als de zon het niet deed; samen met C12 (laadvermogen over de hele lading) | `dashboard/Boiler.md` |
| P1 | 0.5 | Eigen pagina **Warmtepomp** in de zijbalk, in de stijl van de controllerwebsite: overzicht (nu, standen, woonkamer, kamers, boiler, meldingen, controller) en alle instellingen op één plek | `dashboard/Paneel.md` |

Installeren via **Instellingen > Marketplace > Add from link** met `rsatoer/warmtepomp-ha`.

| Map | Wat |
| --- | --- |
| `custom_components/warmtepomp/` | De integratie |
| `controller/` | De controller: ESPHome-bestanden, website, tests, handboek |
| `tests_integratie/` | Test van de integratie met een nagemaakte Home Assistant |
| `tests_paneel/` | Browsertest van de pagina in de zijbalk |
| `OVERDRACHT.md` | De stand van zaken en de afspraken |

## Wat erin zit (blueprints)

| Blueprint | Soort | Wat het doet |
| --- | --- | --- |
| `blueprints/script/warmtepomp/melding_warmtepomp.yaml` | Script | Stuurt een melding naar je telefoon, het dashboard en (bij een storing) de speakers. Hier kies je telefoon, speakers, spraakdienst en stille uren. |
| `blueprints/automation/warmtepomp/warmtepomp_meldingen.yaml` | Automation | Stuurt de meldingen van de warmtepomp-ESP door: storingen met advies, C.M.I. onbereikbaar, onderhoud te laat, de onderhoudstaken "Filter 1/2 schoonmaken", ESP offline en opgelost. |
| `blueprints/automation/warmtepomp/warmtepomp_woonkamer.yaml` | Automation | Woonkamer (H5): weekschema, toeslag als er iemand thuis is, vakantie; de temperaturen stel je in op het dashboard. Stuurt de gewenste en gemeten temperatuur en "verwarmen toegestaan" naar de ESP. |
| `blueprints/automation/warmtepomp/warmtepomp_thermostaat.yaml` | Automation | Thermostaat woonkamer: houdt de ronde thermostaat op het dashboard gelijk met de helper Woonkamer comfort, en het keuzemenu Stand (Automatisch, Koelen, Vakantie) met de schakelaars van de controller. |
| `packages/warmtepomp_thermostaat.yaml` | Package | De thermostaat, het keuzemenu Stand en de sensor HA vraagt nu. Zie `dashboard/Thermostaat.md`. |
| `blueprints/automation/warmtepomp/warmtepomp_boiler.yaml` | Automation | Boiler slim laden (H7c): kiest elke dag het nachtvenster (goedkoopste blok bij een dynamisch contract), wacht op de zon of het weekend, en plant een laadbeurt overdag. Zet alleen instellingen op de controller. Zie `dashboard/Boiler_blueprint.md` (vanaf 0.4.0 doet de integratie dit: `dashboard/Boiler.md`). |
| `packages/energiecontract.yaml` | Package | Het energiecontract (Vast, Variabel, Dynamisch) en het dag/nacht-tarief, op één plek (begin van het tariefblok H6). |
| `packages/warmtepomp_boiler.yaml` | Package | De helpers voor boiler slim laden: weekend overdag, wacht op zon vanaf, het plan. |
| `dashboard/warmtepomp_dashboard.yaml` | Dashboard | Status, meldingen, temperaturen, energie en starts per dag, plus een knop naar de ESP-pagina (werkt thuis). Eerst de helpers uit `dashboard/H3-helpers.md` maken. |
| `dashboard/warmtepomp_tabblad.yaml` | Tabblad | Hetzelfde overzicht als één tabblad, om in een bestaand dashboard te plakken (Bewerken in YAML). |

Later komen erbij: de rest van het tariefblok (H6) en koelen (H8).

## Installeren

1. **Helper**: Instellingen > Apparaten en diensten > Helpers > Helper maken > Schakelaar. Naam: `Warmtepomp testfase`.
2. **Blueprints importeren**: Instellingen > Automatiseringen en scènes > Blueprints > Blueprint importeren. Plak de link naar elk bestand op GitHub.
3. **Script maken**: open de blueprint "Warmtepomp: melding versturen", kies je telefoon, speakers en de rest, en sla op als **Melding warmtepomp**.
4. **Automation maken**: open de blueprint "Warmtepomp: meldingen", kies de sensor Melding, de sensor Melding actief en het script uit stap 3, en sla op.

## Woonkamer (H5) installeren

Nodig: ESP-versie H4 of nieuwer.

1. **Helpers**: het weekschema en vier temperaturen, zie `dashboard/H5-helpers.md`.
2. **Blueprint importeren**: de link naar `warmtepomp_woonkamer.yaml` op GitHub.
3. **Automation maken**: open de blueprint "Warmtepomp: woonkamer", controleer de vier temperatuurhelpers, het schema, de personen, de bewegingssensor en de vijf ESP-entiteiten, en sla op als **Warmtepomp woonkamer**.

De UVR doet pas iets met deze signalen na C4 (CAN-ingangen) en C7 (zijn programma). Tot die tijd zie je op de ESP en het dashboard wat Home Assistant zou vragen.

## Thermostaat woonkamer installeren

Zie `dashboard/Thermostaat.md`: het package plaatsen, de blueprint importeren en het dashboard vervangen.

## Boiler slim laden installeren

Zie `dashboard/Boiler_blueprint.md`: twee packages plaatsen, de blueprint importeren, de automation maken en het dashboard vervangen.

## Bijwerken

Bij een nieuwe versie: Blueprints > drie puntjes bij de blueprint > Blueprint opnieuw importeren. Je keuzes blijven staan.
