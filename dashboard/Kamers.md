# Integratie Warmtepomp: kamers (I1)

Een thermostaat per kamer met eigen weekschema, toeslag en vakantie. De integratie stuurt de kamers elke minuut naar de controller.

**Er verandert niets aan de warmtepomp**, zolang op de controller Regeling op **Woonkamer** staat of er geen stelmotoren zijn. Woonkamer, meldingen en boiler hebben elk hun eigen stand (zie `Woonkamer.md`, `Meldingen.md` en `Boiler.md`).

## Nodig

| Wat | Versie |
| --- | --- |
| Home Assistant | 2026.11 of nieuwer (met de Marketplace) |
| Controller | C10 of nieuwer (actie `esphome.warmtepomp_esp_kamers`) |

## Installeren

1. Ga naar **Instellingen > Marketplace**. Kies rechtsboven **Add from link** en vul `rsatoer/warmtepomp-ha` in. Vraagt hij om een type, kies dan **Integratie**. De eerste keer vraagt de Marketplace om GitHub te koppelen; dat gaat met een code op GitHub, zonder wachtwoord in Home Assistant.
2. Open de repository in de Marketplace en kies **Installeren**. Vraagt hij om een herstart, herstart Home Assistant dan.
3. Ga naar **Instellingen > Apparaten en diensten > Integratie toevoegen** en zoek **Warmtepomp**. De wizard start.

Zonder de Marketplace kan het ook met de hand: zet de map `custom_components/warmtepomp` in `/config/custom_components/` en herstart Home Assistant.

## De wizard

| Stap | Wat je kiest |
| --- | --- |
| Controller | De actie van de controller (`warmtepomp_esp_kamers`), de sensor Kamerregeling en de schakelaar Vakantie. Hij vult ze zelf in als hij ze vindt. |
| Groep 1 t/m 6 | Per groep: regelen ja/nee, de naam, de temperatuur- en vochtsensor, comfort en laag, het weekschema, de toeslag, de bodemtemperatuur en de vochtgrens. De keuken krijgt dezelfde sensoren als de woonkamer. |
| Aanwezigheid | Wie telt als thuis, bewegingssensoren, hoe lang beweging meetelt, de vakantietemperatuur |
| Stand | Uit, Meekijken of Regelen (zie hieronder). Kies **Meekijken**. |

Bij woonkamer en keuken neemt de wizard de temperaturen en het weekschema over van de helpers van de woonkamer (comfort, laag, toeslag, `schedule.warmtepomp_comfort`).

Achteraf wijzigen: **Instellingen > Apparaten en diensten > Warmtepomp > Configureren**. Je kiest dan één onderdeel: de controller, een groep, of aanwezigheid en vakantie.

### Een weekschema maken

1. Ga naar **Instellingen > Apparaten en diensten > Helpers > Helper maken > Schema**.
2. Geef het een naam, bijvoorbeeld *Comfort slaapkamer*.
3. Teken de blokken waarin het comfort moet zijn en sla op.
4. Kies het schema bij de groep (in de wizard of via Configureren). Hetzelfde schema voor meer kamers mag.

Aan is comfort, uit is laag. Zonder schema geldt altijd de comforttemperatuur.

## Wat je krijgt

Home Assistant 2026 zet de ruimte voor de entity-ID. De ID's hieronder zijn voor de woonkamer in de ruimte Woonkamer; bij jou kunnen ze anders zijn.

| Entiteit | Wat |
| --- | --- |
| `climate.woonkamer_warmtepomp_woonkamer` | De thermostaat. Automatisch volgt het weekschema. Draai je eraan, dan gaat hij naar Handmatig met die temperatuur, tot je zelf weer Automatisch kiest. Uit: de klep mag dicht, de controller bewaakt de bodemtemperatuur en het vocht. |
| `sensor.woonkamer_warmtepomp_woonkamer_doel_nu` | Wat de kamer nu vraagt, met de reden (comfort, laag, toeslag, vakantie, handmatig, uit) |
| `sensor.woonkamer_warmtepomp_woonkamer_dauwpunt` | Het dauwpunt uit temperatuur en vocht |
| `number.woonkamer_warmtepomp_woonkamer_comfort`, `_laag`, `_toeslag` | Comfort, laag en toeslag van de kamer, te verschuiven op het dashboard (vanaf 0.2.0) |
| `select.<ruimte>_warmtepomp_kamers_stand` | De stand van het onderdeel Kamers (apparaat Warmtepomp) |

Vanaf 0.2.0 kan de woonkamer ook naar de UVR: zie `dashboard/Woonkamer.md`.

Hernoemen mag. De integratie onthoudt sensoren, schema's, personen en de controller op hun vaste nummer in Home Assistant, niet op hun ID. Krijgt een sensor of thermostaat een andere naam of ruimte, dan werkt alles gewoon door en past het dashboardbestand zich vanzelf aan.

Elke kamer is een apparaat (*Warmtepomp Badkamer* enzovoort), zodat je het een ruimte kunt geven.

Het doel per kamer:

| Situatie | Doel |
| --- | --- |
| Schakelaar Vakantie aan | De vakantietemperatuur |
| Handmatig | De temperatuur die je hebt ingesteld |
| Binnen het weekschema | Comfort, plus de toeslag als er iemand thuis is of als er kort geleden beweging was |
| Buiten het weekschema | Laag |
| Uit | De controller houdt de kamer minstens op de bodemtemperatuur |

### Vakantie (vanaf 0.2.1)

Vakantie hoort bij de mensen, niet bij een kamer. Elke thermostaat heeft de voorinstelling **Vakantie**:

| Op één thermostaat | Gevolg voor het hele huis |
| --- | --- |
| Voorinstelling **Vakantie** | Alle kamers op vakantie (de schakelaar Vakantie van de controller), alle thermostaten tonen Vakantie, melding |
| Voorinstelling **Geen** | Vakantie uit; elke kamer staat weer op zijn eigen stand en temperatuur van vóór de vakantie, melding |
| Op vakantie een **stand** kiezen (Auto, Heat, Cool, Off) | Ook terug van vakantie: vakantie uit, en deze kamer krijgt de gekozen stand |
| Op vakantie aan de **knop** draaien | Verschuift de vakantietemperatuur; vakantie blijft aan |

De melding komt in Home Assistant (de bel) en, als je bij Configureren > Meldingen een telefoon kiest, ook op je telefoon. Ook als Vakantie op de controllerwebsite aan of uit gaat. Vanaf 0.3.0 staat de telefoon bij Meldingen (was: Aanwezigheid en vakantie); zie `Meldingen.md`.

Een sensor die onbereikbaar is, of waarvan temperatuur en vocht samen 6 uur niets nieuws hebben gemeld, gaat als "weg" naar de controller (melding 16 als de kamer regelt). Vanaf 0.3.0 meldt de integratie dat zelf na 15 minuten, met de batterij en het vocht erbij (zie `Meldingen.md`).

## Stand: Uit, Meekijken, Regelen

| Stand | Wat de integratie doet | Waarschuwing bij Reparaties als |
| --- | --- | --- |
| Uit | Stuurt niets naar de controller | de controller op Per kamer staat |
| Meekijken | Stuurt de kamers; de controller toont ze op zijn website | de controller op Per kamer staat |
| Regelen | Stuurt de kamers; jij zet de controller op Per kamer | de controller nog op Woonkamer staat |

De echte schakelaar zit op de controller: website, Instellingen, Geavanceerd, **Regeling per kamer**. Zonder stelmotoren laat Per kamer alleen zien wat elke klep zou doen.

## Het dashboard Kamers

De integratie schrijft het bestand `/config/warmtepomp_kamers.yaml` en houdt het bij. Eén keer instellen:

1. Zet dit in `configuration.yaml`. Staat er al een regel `lovelace:`, zet dan alleen het deel vanaf `dashboards:` eronder.

   ```yaml
   lovelace:
     dashboards:
       warmtepomp-kamers:
         mode: yaml
         title: Kamers
         icon: mdi:home-thermometer
         show_in_sidebar: true
         filename: warmtepomp_kamers.yaml
   ```

2. Herstart Home Assistant. In de zijbalk staat nu **Kamers**.

Wijzig je later kamers, of krijgt een entiteit een andere ID, dan past het dashboard zich aan (pagina verversen). Een voorbeeld staat in `dashboard/kamers_voorbeeld.yaml`. Wil je het dashboard zelf aanpassen, kopieer de inhoud dan naar een eigen dashboard (Bewerken > Ruwe configuratie).

## Testen (Meekijken)

1. Installeer de integratie en doorloop de wizard met stand **Meekijken**.
2. Controleer in Home Assistant per kamer de thermostaat en *Doel nu*: klopt de reden met het weekschema en of er iemand thuis is?
3. Open de website van de controller, **Bediening**. Bij *Verdeler en kamers* staan nu de namen, temperaturen, vocht, dauwpunt en doel. Bovenaan staat "Regeling: woonkamer, zoals nu. Kamergegevens komen binnen".
4. Na een paar minuten staat bij **Grafieken > Kamers** per kamer een lijn.
5. Wil je zien wat elke klep **zou** doen: zet de controller op Regeling **Per kamer** en Kamers op **Regelen**. Zonder stelmotoren verandert er niets aan de warmtepomp.

Let op: in I1 krijgt de UVR de woonkamer nog via de bestaande automatisering *Warmtepomp woonkamer* en de ronde thermostaat. De thermostaat *Warmtepomp Woonkamer* van de integratie telt pas mee met stelmotoren en Per kamer, of na I2.

## Terug naar hoe het was

- Zet Kamers op **Uit**. Na 15 minuten zonder nieuwe gegevens gelden de kamers op de controller als te oud. Staat de controller op Woonkamer, dan deed hij er toch al niets mee.
- Of verwijder de integratie: **Apparaten en diensten > Warmtepomp > drie puntjes > Verwijderen**. De blueprints en helpers blijven staan.
- De stand van vóór de integratie staat op GitHub in de branch `stand-blueprints-c10`.
